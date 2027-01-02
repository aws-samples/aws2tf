
<img src="https://github.com/aws-samples/aws2tf/blob/master/aws2tf.png" width="300" alt="aws2tf" class="center">

----

## Description

aws2tf.py will import into Terraform existing AWS infrastructure, and produce the corresponding Terraform HCL files. 

`aws2tf.py` will also attempt to:

* De-reference hardcoded values into their Terraform addresses.
* Find dependent resources and import them.
* Where possible, remove region and account references and replace with Terraform data values.


Finally aws2tf runs a `terraform plan` command and there should hopefully be no subsequent additions or deletions reported by the terraform plan command as all the appropriate terraform configuration files will have automatically been created.

## Recent Improvements

### AWS provider 6.75 support (January 2027)

* The default Terraform AWS provider version is now **6.75.0**.
* From provider 6.7x, `terraform plan -generate-config-out` writes the generated configuration from the full resource state. That includes computed attributes such as `arn`, `id` and `tags_all`, `""` for unset values, and deprecated blocks. aws2tf now uses the provider schema to turn this back into the configuration older providers generated, before it fixes up the files (`code/fixtf_aws_resources/provider_config_normalizer.py`). The normaliser makes no changes when the output is already in the older form, so older provider versions still work with `-tv`.
* Log streams are no longer imported with their log groups. See [Log streams](#log-streams).
* A few resources that the provider can't import or represent are now skipped, with a message in the log. See [Resources aws2tf skips](#resources-aws2tf-skips).

### Code Optimization (December 2024)

The codebase has been significantly optimized:

* **86.5% code reduction** in resource handlers (1,265 boilerplate functions eliminated)
* **100% coverage** of Terraform AWS provider (1,612 resources supported)
* **Handler system** with `__getattr__` for automatic default handling
* **Base handler utilities** for common transformation patterns
* **Maintained file organization** - 201 service-specific files preserved

See `code/fixtf_aws_resources/README.md` for details on the handler system.

### Extended Resource Support

* **aws_dict_extended.py** - Complete mapping of all 1,582 Terraform AWS resources
* **177 new resources added** including latest AWS services
* **Proper boto3 API mappings** for all resources

See `code/.automation/` for tools and documentation.

## Requirements & Prerequisites

+ MacOS or Linux 
+ Python3 (v3.12.0+)
+ boto3 1.42.16 or later (pip3 install -r requirements.txt).
+ AWS cli (v2) **version 2.31.4 or higher** needs to be installed and you need a login with at least "Read" privileges.
+ Terraform **version v1.12.0** or higher needs to be installed. (recommend you avoid early point releases eg. 1.9.0/1.9.1)
+ jq **version 1.6 or higher**

## Optional but recommended

+ pyenv - to help manage Python versions and environments (https://github.com/pyenv/pyenv)
+ tfenv - - to help manage multiple Terraform versions (https://github.com/tfutils/tfenv)
+ trivy **version 0.67.0 or later**  (https://aquasecurity.github.io/trivy/v0.54/)


(*This tool is currently developed/tested using Python 3.13.7 on macOS 15.7*)

----

## Quickstart guide to using the tool

Running the tool in your local shell (bash) required these steps:
1. Unzip or clone this git repo into an empty directory.
    
    For AWS provider version 6.0.0 and above use:

    ```bash
    git clone https://github.com/aws-samples/aws2tf.git
    ```

    *For the legacy version 5.x of the AWS provider use:*

    ```bash
    git clone -b v5 https://github.com/aws-samples/aws2tf.git
    ```

2. login to the AWS cli  (aws configure).
3. Install the requirements:

```bash
pip3 install -r requirements.txt
```

4. run the tool - see usage guide below.

-----

## Usage Guide

### Help options

To see the command line help use:

```bash
./aws2tf.py -h
```

or for more extensive help:

```bash
./aws2tf.py -l
```

### The First Run

To generate the terraform files for all the VPC's in your account/region:

```bash
./aws2tf.py -t vpc
```

or for a specific VPC:

```bash
./aws2tf.py -t aws_vpc -i vpc-xxxxxxxxxx
```

You can also instead of using predefined types use the direct Terraform resource names:

```bash
./aws2tf.py -t aws_sagemaker_domain
```

You can also combine type requests by using a comma delimited list:

```bash
./aws2tf.py -t vpc,efs,aws_sagemaker_domain
```

By default aws2tf generates a separate aws_xxxx.tf file for every resource it finds, if you would prefer to have them all merged into a single file (main.tf)
use the -s option:

```bash
./aws2tf.py -t vpc -s
```

### Adding (merging) resources:

Now you can add whatever resources you want by using the -m (merge) flag:

To add all ECS resources:

```bash
./aws2tf.py -t ecs -m
```

You can see all the supported types (-t [type]) by using -l (long help) option: `./aws2tf.py -l`

You can also import just a specific resource by passing it's AWS resource name, in this example all the existing resources and the newly merged resources will be put into a single (main.tf) file as the -s option is included:

```bash
./aws2tf.py -t eks -i my-cluster-name -m -s
```

or for a specific domain:

```bash
./aws2tf.py -t aws_sagemaker_domain -i d-xxxxxxxxx -m 
```

Add a specific S3 bucket:

```bash
./aws2tf.py -t aws_s3_bucket -i my_bucket_name -m
```


### Importing from a deployed stack

Often Organisations (and AWS blogs/workshops) deploy resources for use using a stack.

aws2tf can convert these to terraform for you using the stack type with the -i [stack name] option

```bash
./aws2tf.py -t stack -i <stack name>
```

Note: stack cannot be combined with other types in the same -t list.


### Getting everything in an account

Finally you can scan everything in your account by simply running:

```bash
./aws2tf.py
```

But this is **Not recommended** as this will take quite some time to complete!

You can also try the experimental fast mode which uses multi threading to speed things up:

```bash
./aws2tf.py -f
```

## Advanced Options

### Overriding the Terraform version

You can override the default Terraform AWS provider version (currently 6.75.0) by using the -tv flag

```bash
./aws2tf.py -t vpc -tv 6.53.0
```

You need to ensure the provider version you specify is valid, as (currently) the version is just passed straight through without any validation checks 


### Importing EC2 instances by tag

You can import EC2 instances selectively by using the -ec2tag option

```bash
./aws2tf.py -t aws_instance -ec2tag "project:my value"
```

The above will only import instances that have a tag key/value pair of "project" and a value of "my value"


### Using Terraform data resources


These flags will cause aws2tf to use data sources (rather than resources) for certain types - useful for enterprises where for example networking components are provided by a different team, the available flags are:

* -dnet:  uses Terraform data sources for aws_vpc, aws_subnet
* -dsgs:  uses Terraform data sources for aws_security_group
* -dkms:  uses Terraform data sources for aws_kms_key
* -dkey:  uses Terraform data sources for aws_key_pair

Please raise an issue if you'd like to see this expanded to other types.


### Excluding resources

Exclude resource types (comma delimited list) from an import:

```bash
./aws2tf.py -t vpc -e aws_security_group
```

Skip any resource whose name contains a given string:

```bash
./aws2tf.py -t vpc -sn test
```


### Log streams

Log groups are imported, but their log streams are not. Services such as Lambda, ECS and Bedrock AgentCore create new log streams all the time, and the streams disappear when their events expire. So imported streams quickly stop matching AWS, and in busy accounts they can make up most of an import.

To import the log streams of a specific log group, ask for them explicitly:

```bash
./aws2tf.py -t aws_cloudwatch_log_stream -i <log-group-name>
```

This imports every stream in the group, together with the log group itself.


### Resources aws2tf skips

aws2tf skips these resources and writes the reason to the log:

| Resource | Skipped when | Reason |
|---|---|---|
| `aws_route53_record` | The hosted zone is linked to AWS Cloud Map | Cloud Map creates and deletes these records as instances register, and only Cloud Map can change them. |
| `aws_bedrockagent_agent` | The agent has no prompt override configuration | The AWS provider crashes reading these agents, which cancels the rest of the import. |
| `aws_sagemaker_domain`, and its user profiles, apps and spaces | The domain has no VPC or subnets (for example SageMaker Unified Studio domains with public internet access only) | The Terraform resource requires `vpc_id` and `subnet_ids`. |
| `aws_sagemaker_space` | The space has a custom file system that isn't EFS (for example S3) | The Terraform resource only supports EFS custom file systems. |

Route 53 records that use a routing policy (weighted, latency, failover, geolocation or multivalue answer) are imported with their set identifier, as `ZONEID_NAME_TYPE_SETIDENTIFIER`.


### Other useful flags

* -w / --warn:      show warning messages
* --status:         show STATUS messages every 20 seconds
* -v / --validate:  validate and exit
* -a / --accept:    accept expected plan changes
* --resume:         resume from Stage 7 (validation/import) in an existing workspace

----------


## Reporting Errors

You may come across some kind of error as trying to test everyone's AWS combinations in advance isn't possible.

**If you happen to find one of these errors please open an issue [here](https://github.com/aws-samples/aws2tf/issues) and paste in the error and it will get fixed.**

For stacks (-t stack option) look for these two files in the generated/tf* directory - and paste their contents into the issue:

* stack-unprocessed.err
* stack-null.err

---

## Testing

aws2tf includes a comprehensive test suite with 267 tests covering all critical functionality.

### Running Tests

```bash
# Install test dependencies
pip install -r requirements-test.txt

# Run all tests
pytest

# Run with coverage report
pytest --cov=code --cov=aws2tf --cov-report=html

# Run specific test categories
pytest tests/unit/              # Unit tests only
pytest tests/integration/       # Integration tests only
pytest -m performance          # Performance tests only
```

### Test Coverage

- **267 tests** covering input validation, file operations, resource discovery, and more
- **96% coverage** for context.py
- **91% coverage** for build_lists.py
- **25% overall coverage** with focus on critical code paths

See [tests/README.md](tests/README.md) for detailed testing documentation.

---

## Running aws2tf as a container

See the instructions [here](https://github.com/aws-samples/aws2tf/blob/master/README-docker.md)

Note you do not need to clone this repo if you want to run aws2tf as a container

---

## Supported Resources

### Supported Stack Resources (subject to ongoing testing)

see [here](https://github.com/aws-samples/aws2tf/blob/master/Stack-Resources.md) for a list

### Supported Terraform Resources (subject to ongoing testing)

see [here](https://github.com/aws-samples/aws2tf/blob/master/Terraform-Resources.md) for a list

----

### Terraform State

aws2tf maintains state in its own local directory:

generated/tf.<account-number>.<region>/

When using cumulative mode this same state file is used / added to.

It is not possible at this time to use your own state location (eg. on s3)


----

**October  2024**

*The python version of this tool `aws2tf.py` has now superseded the old bash script version.*
*You can still find and use the old version in the bash-version branch`*

```bash
git clone -b bash-version https://github.com/aws-samples/aws2tf.git
``` 


