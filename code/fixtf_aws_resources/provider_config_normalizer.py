"""
Normalise `terraform plan -generate-config-out` output from newer AWS providers.

From AWS provider 6.7x the generated configuration is written from the full
resource state instead of only the configurable arguments. Compared with the
6.53 output it adds:

  * computed-only attributes (arn, unique_id, create_date, ...)  -> "Value for
    unconfigurable attribute"
  * the top-level id attribute                                   -> "Invalid or
    unknown key" on some resources
  * "" for unset optional+computed attributes (name_prefix, ...) -> "Conflicting
    configuration arguments" (name vs name_prefix)
  * "" instead of null for unset optional attributes
  * deprecated blocks (aws_iam_role inline_policy, aws_s3_bucket grant /
    versioning / server_side_encryption_configuration / lifecycle_rule, ...)

It also drops top-level tags_all. The schema marks it optional+computed, but it is
the provider-computed merge of tags and default_tags, and terraform warns
"Argument is computed ... A future version of the provider will reject it".

normalize() rewrites the lines of one generated resource so the fixtf handlers
see the same shape of configuration the 6.53 provider produced. The rules are
driven by the provider schema (`terraform providers schema -json`), so the
function is a no-op for output that is already in the older format.
"""

import json
import logging
import re
import subprocess
import threading

log = logging.getLogger('aws2tf')

_PROVIDER = "registry.terraform.io/hashicorp/aws"
_schemas = None          # resource type -> schema block, loaded once per run
_schema_failed = False
_schema_lock = threading.Lock()

_RES = re.compile(r'^\s*resource\s+"([^"]+)"\s+"[^"]+"\s*\{')
_BLOCK = re.compile(r'^\s*([A-Za-z0-9_]+)\s*\{\s*$')
_ATTR = re.compile(r'^(\s*)([A-Za-z0-9_]+)\s*=\s*(.*?)\s*$')


def _load_schemas():
    """Read the provider schema from the current (initialised) workspace."""
    global _schemas, _schema_failed
    if _schemas is not None or _schema_failed:
        return _schemas
    with _schema_lock:
        if _schemas is not None or _schema_failed:
            return _schemas
        try:
            out = subprocess.run(["terraform", "providers", "schema", "-json"],
                                 capture_output=True, text=True, check=True).stdout
            _schemas = json.loads(out)["provider_schemas"][_PROVIDER]["resource_schemas"]
        except Exception as e:
            _schema_failed = True
            log.warning("provider_config_normalizer: could not load provider schema - "
                        "generated config will not be normalised: %s", e)
    return _schemas


def _depth_delta(s):
    """Net change in ( [ { nesting, ignoring brackets inside quoted strings."""
    d = 0
    in_str = False
    esc = False
    for ch in s:
        if in_str:
            if esc:
                esc = False
            elif ch == '\\':
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch in '([{':
            d += 1
        elif ch in ')]}':
            d -= 1
    return d


def _value_end(lines, i, value):
    """Index of the last line of the attribute value starting on line i."""
    if value.startswith('<<'):
        term = value[2:].lstrip('-').strip()
        j = i + 1
        while j < len(lines) and lines[j].strip() != term:
            j += 1
        return min(j, len(lines) - 1)
    d = _depth_delta(value)
    j = i
    while d > 0 and j + 1 < len(lines):
        j += 1
        d += _depth_delta(lines[j])
    return j


def _block_end(lines, i):
    """Index of the closing brace of the nested block opened on line i."""
    d = 1
    j = i
    while d > 0 and j + 1 < len(lines):
        j += 1
        s = lines[j]
        m = _ATTR.match(s)
        if m:
            j = _value_end(lines, j, m.group(3))
        elif _BLOCK.match(s):
            d += 1
        elif s.strip() == '}':
            d -= 1
    return j


def _kind(attr):
    if attr is None:
        return None
    if attr.get("required"):
        return "required"
    if attr.get("optional") and attr.get("computed"):
        return "optional_computed"
    if attr.get("optional"):
        return "optional"
    if attr.get("computed"):
        return "computed"
    return None


def normalize(ttft, lines):
    """Return the lines of one generated resource in 6.53-style form."""
    schemas = _load_schemas()
    if not schemas:
        return lines
    out = []
    stack = []            # schema blocks for the current nesting; None = unknown
    i = 0
    n = len(lines)
    while i < n:
        t1 = lines[i]
        s = t1.strip()
        m = _RES.match(t1)
        if m:
            rtype = m.group(1)
            stack = [schemas.get(rtype, {}).get("block")]
            out.append(t1)
            i += 1
            continue
        if not stack:
            out.append(t1)
            i += 1
            continue
        block = stack[-1]
        if s == '}':
            stack.pop()
            out.append(t1)
            i += 1
            continue
        m = _BLOCK.match(t1)
        if m:
            child = None
            if block is not None:
                bt = block.get("block_types", {}).get(m.group(1))
                if bt is not None:
                    child = bt.get("block")
                    if child is not None and child.get("deprecated"):
                        # deprecated block (eg inline_policy) - not emitted by 6.53
                        i = _block_end(lines, i) + 1
                        continue
            stack.append(child)
            out.append(t1)
            i += 1
            continue
        m = _ATTR.match(t1)
        if m:
            name = m.group(2)
            value = m.group(3)
            end = _value_end(lines, i, value)
            kind = None
            if block is not None:
                kind = _kind(block.get("attributes", {}).get(name))
            drop = False
            if kind == "computed":
                drop = True                     # unconfigurable attribute
            elif name == "id" and len(stack) == 1:
                drop = True                     # top-level id
            elif name == "tags_all" and len(stack) == 1:
                drop = True                     # provider-computed (tags + default_tags)
            elif value == '""' and kind == "optional_computed":
                drop = True                     # eg name_prefix = "" conflicts with name
            if drop:
                i = end + 1
                continue
            if value == '""' and kind == "optional":
                out.append(m.group(1) + name + " = null\n")
                i = end + 1
                continue
            out.extend(lines[i:end + 1])
            i = end + 1
            continue
        out.append(t1)
        i += 1
    return out
