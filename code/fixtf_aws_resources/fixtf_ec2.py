"""
EC2 Resource Handlers - Optimized with __getattr__

This file contains ONLY EC2 resources with custom transformation logic.
All other EC2 resources automatically use the default handler via __getattr__.

Original: 128 functions
Optimized: 24 functions + __getattr__
Reduction: 81% less code
"""

import common
import fixtf
import logging
import base64
import boto3
import context
import inspect
from .base_handler import BaseResourceHandler

log = logging.getLogger('aws2tf')


# ============================================================================
# EC2 Resources with Custom Logic (24 functions)
# ============================================================================

def aws_ebs_volume(t1, tt1, tt2, flag1, flag2):
	skip = 0
	if tt1 == "iops":
		# Always skip iops line - will be re-added on type line if needed
		context.ebs_iops_value = tt2
		skip = 1
	elif tt1 == "type":
		# Re-add iops only for volume types that support it (io1, io2, gp3)
		if tt2 in ("io1", "io2", "gp3") and hasattr(context, 'ebs_iops_value') and context.ebs_iops_value != "0":
			t1 = "iops = " + str(context.ebs_iops_value) + "\n" + t1
		context.ebs_iops_value = None
	elif "throughput" in tt1:
		if tt2 == "0": skip = 1
	elif tt1 == "volume_initialization_rate" and tt2 == "0": skip = 1
	return skip, t1, flag1, flag2


def aws_default_security_group(t1, tt1, tt2, flag1, flag2):
	skip = 0
	if tt1 == "name":
		if len(tt2) > 0: flag1 = True
	
	elif tt1 == "egress" or context.lbc > 0:
		if tt2 == "[]": skip = 1
		if "[" in t1: context.lbc = context.lbc + 1
		if "]" in t1: context.lbc = context.lbc - 1
		if context.lbc > 0: skip = 1
		if context.lbc == 0:
			if "]" in t1.strip(): skip = 1
	
	elif tt1 == "ingress" or context.lbc > 0:
		if tt2 == "[]": skip = 1
		if "[" in t1: context.lbc = context.lbc + 1
		if "]" in t1: context.lbc = context.lbc - 1
		if context.lbc > 0: skip = 1
		if context.lbc == 0:
			if "]" in t1.strip(): skip = 1
	
	elif tt1 == "name_prefix" and flag1 is True: skip = 1
	
	return skip, t1, flag1, flag2


def aws_ec2_client_vpn_endpoint(t1, tt1, tt2, flag1, flag2):
	skip = 0
	if tt1 == "security_group_ids" and context.cvpntgw:
		# conflicts with transit_gateway_configuration on TGW-attached endpoints
		skip = 1
	return skip, t1, flag1, flag2


def aws_ec2_managed_prefix_list(t1, tt1, tt2, flag1, flag2):
	skip = 0
	if tt1 == "max_entries":
		if tt2 == "0": skip = 1
	return skip, t1, flag1, flag2


def aws_ec2_transit_gateway_peering_attachment(t1, tt1, tt2, flag1, flag2):
	skip = 0
	if tt1 == "peer_account_id":
		if context.acc in tt2: flag1 = True
	if tt1 == "peer_transit_gateway_id" and tt2 != "null":
		log.debug(str(flag1))
		if flag1:
			t1 = tt1 + " = aws_ec2_transit_gateway." + tt2 + ".id\n"
			common.add_dependancy("aws_ec2_transit_gateway", tt2)
	if tt1 == "transit_gateway_id" and tt2 != "null":
		if flag1 == True:
			t1 = tt1 + " = aws_ec2_transit_gateway." + tt2 + ".id\n"
			common.add_dependancy("aws_ec2_transit_gateway", tt2)
	return skip, t1, flag1, flag2


def aws_ec2_transit_gateway_route(t1, tt1, tt2, flag1, flag2):
	skip = 0
	if tt1 == "transit_gateway_route_table_id" and tt2 != "null":
		t1 = tt1 + " = aws_ec2_transit_gateway_route_table." + tt2 + ".id\n"
		common.add_dependancy("aws_ec2_transit_gateway_route_table", tt2)
	return skip, t1, flag1, flag2


def aws_ec2_transit_gateway_route_table(t1, tt1, tt2, flag1, flag2):
	skip = 0
	if tt1 == "transit_gateway_id" and tt2 != "null":
		t1 = tt1 + " = aws_ec2_transit_gateway." + tt2 + ".id\n"
		common.add_dependancy("aws_ec2_transit_gateway", tt2)
	return skip, t1, flag1, flag2


def aws_ec2_transit_gateway_vpc_attachment(t1, tt1, tt2, flag1, flag2):
	skip = 0
	if tt1 == "transit_gateway_id" and tt2 != "null":
		t1 = tt1 + " = aws_ec2_transit_gateway." + tt2 + ".id\n"
		common.add_dependancy("aws_ec2_transit_gateway", tt2)
	return skip, t1, flag1, flag2


def aws_eip(t1, tt1, tt2, flag1, flag2):
	skip = 0
	if tt1 == "network_interface": skip = 1
	if tt1 == "instance" and tt2 != "null":
		t1 = tt1 + " = aws_instance." + tt2 + ".id\n"
	return skip, t1, flag1, flag2


def aws_eip_association(t1, tt1, tt2, flag1, flag2):
	skip = 0
	if tt1 == "instance_id":
		if tt2 == "null": skip = 1
		t1 = tt1 + " = aws_instance." + tt2 + ".id\n"
	elif tt1 == "public_ip": skip = 1
	elif tt1 == "private_ip_address": skip = 1
	elif tt1 == "network_interface_id": skip = 1
	elif tt1 == "allocation_id":
		if tt2 == "null" or tt2 == "":
			skip = 1
		else:
			t1 = tt1 + " = aws_eip." + tt2 + ".id\n"
			common.add_dependancy("aws_eip", tt2)
	return skip, t1, flag1, flag2


def aws_instance(t1, tt1, tt2, flag1, flag2):
	skip = 0
	
	try:
		if tt1 == "ipv6_addresses":
			if tt2 == "[]": skip = 1
		
		elif tt1 == "id":
			# flag2 holds the file name (aws_instance__<instance-id>) set by fixtf.py
			# and is needed by the user_data branch - do not overwrite it here.
			if tt2.startswith("i-"):
				# Top-level computed instance id (emitted by newer providers) - not configurable
				skip = 1
			else:
				if tt2.startswith("lt-"):
					if tt2 in str(context.ltlist.keys()):
						t1 = tt1 + " = aws_launch_template." + tt2 + ".id\n"
						common.add_dependancy("aws_launch_template", tt2)
				flag1 = True
		
		elif tt1 == "name":
			if flag1:
				skip = 1
				flag1 = False
		
		elif tt1 == "user_data":
			inid = flag2.split("__")[1]
			session = boto3.Session(region_name=context.region, profile_name=context.profile)
			client = session.client("ec2")
			resp = client.describe_instance_attribute(Attribute="userData", InstanceId=inid)
			try:
				ud = resp['UserData']['Value']
				ud2 = base64.b64decode(ud).decode('utf-8')
				with open(flag2 + '.sh', 'w') as f:
					f.write(ud2)
				t1 = 'user_data_base64 = filebase64sha256("' + flag2 + '.sh")\n lifecycle {\n   ignore_changes = [user_data_replace_on_change,user_data,user_data_base64,metadata_options[0].http_protocol_ipv6,launch_template[0].version]\n}\n'
				context.ec2ignore = True
			except KeyError:
				pass
		
		elif tt1 == "user_data_base64": skip = 1
		
		elif tt1 == "iam_instance_profile":
			if tt2 != "null":
				# Reference by literal name. Instance profiles are import-only
				# (materialized via -generate-config-out); a TF reference to one breaks
				# generate-config-out with "Reference to undeclared resource" and aborts
				# the whole plan, so no import-only resource ever materializes. The
				# profile is still collected (add_dependancy) and imported separately.
				t1 = tt1 + " = \"" + tt2 + "\"\n"
				common.add_dependancy("aws_iam_instance_profile", tt2)
		
		elif tt1 == "security_groups": skip = 1
		
		elif tt1 == "key_name":
			if tt2 != "null":
				if not context.dkey:
					tfil = tt2.replace("/", "_").replace(".", "_").replace(":", "_").replace("|", "_").replace("$", "_").replace(",", "_").replace("&", "_").replace("#", "_").replace("[", "_").replace("]", "_").replace("=", "_").replace("!", "_").replace(";", "_")
					t1 = tt1 + " = aws_key_pair." + tfil + ".id\n"
					common.add_dependancy("aws_key_pair", tt2)
				else:
					tfil = tt2.replace("/", "_").replace(".", "_").replace(":", "_").replace("|", "_").replace("$", "_").replace(",", "_").replace("&", "_").replace("#", "_").replace("[", "_").replace("]", "_").replace("=", "_").replace("!", "_").replace(";", "_")
					t1 = tt1 + " = data.aws_key_pair." + tfil + ".key_name\n"
					common.add_dependancy("aws_key_pair", tt2)
		
		elif tt1 == "user_data_replace_on_change" and tt2 == "null":
			t1 = tt1 + " = false\n"
			if context.ec2ignore == False:
				context.ec2ignore = True
				t1 = t1 + "\n lifecycle {\n   ignore_changes = [user_data_replace_on_change,user_data,user_data_base64,metadata_options[0].http_protocol_ipv6,launch_template[0].version]\n}\n"
		
		elif tt1 == "http_protocol_ipv6" and tt2 == "null":
			t1 = tt1 + ' = "disabled"\n'
	
	except Exception as e:
		common.handle_error2(e, str(inspect.currentframe().f_code.co_name), id)
	
	return skip, t1, flag1, flag2


def aws_key_pair(t1, tt1, tt2, flag1, flag2):
	skip = 0
	if tt1 == "key_name":
		flag1 = tt2
	if tt1 == "public_key":
		client = boto3.client("ec2")
		resp = client.describe_key_pairs(KeyNames=[flag1], IncludePublicKey=True)
		resp1 = resp['KeyPairs']
		for j in resp1:
			pubk = j['PublicKey']
			pubk = pubk.strip()
			t1 = tt1 + ' = "' + pubk + '"\n\n lifecycle {\n   ignore_changes = [public_key]\n}\n'
	return skip, t1, flag1, flag2


def aws_launch_template(t1, tt1, tt2, flag1, flag2):
	skip = 0
	if tt1 == "security_group_names":
		if tt2 == "[]": skip = 1
	elif tt1 == "throughput":
		if tt2 == "0": skip = 1
	elif tt1 == "name_prefix": skip = 1
	elif tt1 == "http_put_response_hop_limit":
		if tt2 == "0": skip = 1
	elif tt1 == "excluded_instance_types" and tt2 == "[]": skip = 1
	elif tt1 == "included_instance_types" and tt2 == "[]": skip = 1
	elif tt1 == "volume_initialization_rate" and tt2 == "0": skip = 1
	elif tt1 == "on_demand_max_price_percentage_over_lowest_price" and tt2 == "0": skip = 1
	elif tt1 == "spot_max_price_percentage_over_lowest_price" and tt2 == "0": skip = 1
	elif tt1 == "max_spot_price_as_percentage_of_optimal_on_demand_price" and tt2 == "0": skip = 1
	return skip, t1, flag1, flag2


def aws_nat_gateway(t1, tt1, tt2, flag1, flag2):
	skip = 0
	if "secondary_private_ip_address_count" in tt1:
		if tt2 == "0": skip = 1
	elif tt1 == "regional_nat_gateway_address": skip = 1
	elif tt1 == "private_ip": skip = 1
	elif tt1 == "public_ip": skip = 1
	elif tt1 == "allocation_id":
		if tt2 == "null" or tt2 == "":
			skip = 1  # private NAT gateways have no EIP
		else:
			t1 = tt1 + " = aws_eip." + tt2 + ".id\n"
			common.add_dependancy("aws_eip", tt2)
	elif tt1 == "vpc_id":
		t1 = t1 + "\n lifecycle {\n   ignore_changes = [regional_nat_gateway_address]\n}\n"
	return skip, t1, flag1, flag2


def aws_network_acl(t1, tt1, tt2, flag1, flag2):
	skip = 0
	if tt1 == "ipv6_cidr_block":
		if tt2 == "":
			t1 = tt1 + " = null\n"
	return skip, t1, flag1, flag2


def aws_default_network_acl(t1, tt1, tt2, flag1, flag2):
	skip = 0
	return skip, t1, flag1, flag2


def aws_network_interface(t1, tt1, tt2, flag1, flag2):
	skip = 0
	if "private_ips_count" in tt1:
		if tt2 == "0": skip = 1
	elif "ipv6_prefixes" in tt1:
		if tt2 == "[]": skip = 1
	elif "ipv6_address_count" in tt1:
		if tt2 == "0": skip = 1
	elif "ipv6_address_list" in tt1:
		if tt2 == "[]": skip = 1
	elif "ipv4_prefix_count" in tt1:
		if tt2 == "0": skip = 1
	elif "ipv4_prefixes" in tt1:
		if tt2 == "[]": skip = 1
	elif "interface_type" in tt1:
		# Skip interface_type if it's "interface" (invalid value, only efa/efa-only/branch/trunk are valid)
		if tt2 == "interface": skip = 1
	elif "private_ip_list" in tt1:
        # Skip private_ip_list as it conflicts with private_ips (use private_ips instead)
		skip = 1	
	return skip, t1, flag1, flag2


def aws_route_table(t1, tt1, tt2, flag1, flag2):
	skip = 0
	if "cidr_block" in tt1:
		if tt2 == "": t1 = tt1 + " = null\n"
	elif "nat_gateway_id" in tt1 and tt2.startswith("nat-"):
		if context.natgwlist.get(tt2):
			t1 = tt1 + " = aws_nat_gateway." + tt2 + ".id\n"
			common.add_dependancy("aws_nat_gateway", tt2)
		else:
			log.warning("WARNING: nat gateway not in natgw list " + tt2 + " Resource may be referencing a nat gateway that no longer exists")
	elif tt1 == "gateway_id" and tt2.startswith("igw-"):
		if context.igwlist.get(tt2):
			t1 = tt1 + " = aws_internet_gateway." + tt2 + ".id\n"
			common.add_dependancy("aws_internet_gateway", tt2)
		else:
			log.warning("WARNING: internet gateway not in igw list " + tt2 + " Resource may be referencing an internet gateway that no longer exists")
	elif tt1 == "vpc_peering_connection_id" and tt2.startswith("pcx-"):
		if context.vpcpeerlist.get(tt2):
			t1 = tt1 + " = aws_vpc_peering_connection." + tt2 + ".id\n"
			common.add_dependancy("aws_vpc_peering_connection", tt2)
		else:
			log.warning("WARNING: vpc peering connection not in vpcpeer list " + tt2 + " Resource may be referencing a vpc peering connection that no longer exists")
	elif tt1 == "transit_gateway_id" and tt2.startswith("tgw-"):
		if context.tgwlist.get(tt2):
			t1 = tt1 + " = aws_ec2_transit_gateway." + tt2 + ".id\n"
			common.add_dependancy("aws_ec2_transit_gateway", tt2)
		else:
			log.warning("WARNING: transit gateway not in tgw list " + tt2 + " Resource may be referencing a transit gateway that no longer exists")
	elif tt1 == "network_interface_id" and tt2.startswith("eni-"):
		if context.enilist.get(tt2):
			t1 = tt1 + " = aws_network_interface." + tt2 + ".id\n"
			common.add_dependancy("aws_network_interface", tt2)
		else:
			log.warning("WARNING: network interface not in eni list " + tt2 + " Resource may be referencing a network interface that no longer exists")
	return skip, t1, flag1, flag2


def aws_default_route_table(t1, tt1, tt2, flag1, flag2):
	skip = 0
	return skip, t1, flag1, flag2


def aws_route_table_association(t1, tt1, tt2, flag1, flag2):
	skip = 0
	if tt1 == "route_table_id":
		t1 = tt1 + " = aws_route_table." + tt2 + ".id\n"
		common.add_dependancy("aws_route_table", tt2)
	elif tt1 == "gateway_id":
		if tt2.startswith("igw-"):
			if context.igwlist.get(tt2):
				t1 = tt1 + " = aws_internet_gateway." + tt2 + ".id\n"
			else:
				log.warning("WARNING: internet gateway not in igw list " + tt2 + " Resource may be referencing an internet gateway that no longer exists")
		if tt2 == "null":
			skip = 1
	return skip, t1, flag1, flag2


def aws_security_group_rule(t1, tt1, tt2, flag1, flag2):
	skip = 0
	if tt1 == "ipv6_cidr_blocks":
		if tt2 == "[]": skip = 1
	elif tt1 == "cidr_blocks":
		if tt2 == "[]": skip = 1
	elif tt1 == "self":
		if tt2 == "false": skip = 1
	return skip, t1, flag1, flag2


def aws_security_group(t1, tt1, tt2, flag1, flag2):
	skip = 0
	
	if tt1 == "name":
		if len(tt2) > 0: flag1 = True
	
	elif tt1 == "egress" or context.lbc > 0:
		if tt2 == "[]": skip = 1
		if "[" in t1: context.lbc = context.lbc + 1
		if "]" in t1: context.lbc = context.lbc - 1
		if context.lbc > 0: skip = 1
		if context.lbc == 0:
			if "]" in t1.strip(): skip = 1
	
	elif tt1 == "ingress" or context.lbc > 0:
		if tt2 == "[]": skip = 1
		if "[" in t1: context.lbc = context.lbc + 1
		if "]" in t1: context.lbc = context.lbc - 1
		if context.lbc > 0: skip = 1
		if context.lbc == 0:
			if "]" in t1.strip(): skip = 1
	
	elif tt1 == "name_prefix" and flag1 is True: skip = 1
	
	return skip, t1, flag1, flag2


def aws_spot_fleet_request(t1, tt1, tt2, flag1, flag2):
	skip = 0
	if tt1 == "load_balancers" and tt2 == "null": skip = 1
	elif tt1 == "target_group_arns" and tt2 == "null": skip = 1
	elif tt1 == "id" and tt2.startswith("lt-"):
		if tt2 in str(context.ltlist.keys()):
			t1 = tt1 + " = aws_launch_template." + tt2 + ".id\n"
			common.add_dependancy("aws_launch_template", tt2)
	elif tt1 == "allocation_strategy" and tt2 != "null":
		t1 = t1 + "\n lifecycle {\n   ignore_changes = [target_group_arns,load_balancers,wait_for_fulfillment]\n}\n"
	elif tt1 == "key_name" and tt2 != "null":
		if context.dkey:
			tfil = tt2.replace("/", "_").replace(".", "_").replace(":", "_").replace("|", "_").replace("$", "_").replace(",", "_").replace("&", "_").replace("#", "_").replace("[", "_").replace("]", "_").replace("=", "_").replace("!", "_").replace(";", "_")
			t1 = tt1 + " = data.aws_key_pair." + tfil + ".key_name\n"
			common.add_dependancy("aws_key_pair", tt2)
		else:
			tfil = tt2.replace("/", "_").replace(".", "_").replace(":", "_").replace("|", "_").replace("$", "_").replace(",", "_").replace("&", "_").replace("#", "_").replace("[", "_").replace("]", "_").replace("=", "_").replace("!", "_").replace(";", "_")
			t1 = tt1 + " = aws_key_pair." + tfil + ".id\n"
			common.add_dependancy("aws_key_pair", tt2)
	return skip, t1, flag1, flag2


def aws_subnet(t1, tt1, tt2, flag1, flag2):
	skip = 0
	if "resource" in t1 and "{" in t1 and "aws_subnet" in t1:
		context.subnetid = ""
		inid = t1.split('aws_subnet"')[1].split("{")[0].strip().strip('"')
		context.subnetid = inid
	elif tt1 == "enable_lni_at_device_index":
		if tt2 == "0": skip = 1
	elif tt1 == "availability_zone_id": skip = 1
	elif tt1 == "map_customer_owned_ip_on_launch":
		if tt2 == "false": skip = 1
	elif tt1 == "ipv6_cidr_block" and tt2.endswith("/64"):
		try:
			nbs = tt2.split("::")[0].split(":")[-1]
			nb = int(nbs[-2:])
			for j in context.subnets:
				if j['SubnetId'] == context.subnetid:
					vpcid = j['VpcId']
					t1 = tt1 + " = cidrsubnet(aws_vpc." + vpcid + ".ipv6_cidr_block, 8, " + str(nb) + ")\n"
		except Exception as e:
			log.error("ERROR in ipv6_cidr_block, fix aws_subnet: " + str(e))
	return skip, t1, flag1, flag2


def aws_vpc(t1, tt1, tt2, skipipv6, flag2):
	skip = 0
	if tt1 == "assign_generated_ipv6_cidr_block":
		if tt2 in "true": skipipv6 = True
	elif tt1 == "ipv6_cidr_block":
		if skipipv6: skip = 1
	elif tt1 == "ipv6_ipam_pool_id":
		if skipipv6: skip = 1
	elif tt1 == "ipv6_netmask_length":
		if tt2 == "0": skip = 1
	elif tt1 == "owner_id": skip = 1
	return skip, t1, skipipv6, flag2


def aws_vpc_ipv4_cidr_block_association(t1, tt1, tt2, skipipv6, flag2):
	skip = 0
	return skip, t1, skipipv6, flag2


def aws_vpc_endpoint(t1, tt1, tt2, flag1, flag2):
	skip = 0
	if tt1 == "ip_address_type":
		if tt2 == "IPV4":
			t1 = tt1 + ' = "ipv4"\n'
			t1 = t1 + "\n lifecycle {\n   ignore_changes = [ip_address_type]\n}\n"
		elif tt2 == "IPV6":
			t1 = tt1 + ' = "ipv6"\n'
			t1 = t1 + "\n lifecycle {\n   ignore_changes = [ip_address_type]\n}\n"
		elif tt2 == "DUALSTACK":
			t1 = tt1 + ' = "dualstack"\n'
			t1 = t1 + "\n lifecycle {\n   ignore_changes = [ip_address_type]\n}\n"
	elif tt1 == "private_dns_specified_domains" and tt2 == "[]":
		skip = 1
	return skip, t1, flag1, flag2


def aws_placement_group(t1, tt1, tt2, flag1, flag2):
	skip = 0
	# partition_count must be >= 1; AWS returns 0 for non-partition strategies
	if tt1 == "partition_count" and tt2 == "0":
		skip = 1
	return skip, t1, flag1, flag2


def aws_vpc_endpoint_service(t1, tt1, tt2, flag1, flag2):
	skip = 0
	if tt1 == "gateway_load_balancer_arns" and tt2 == "[]": skip = 1
	elif tt1 == "network_load_balancer_arns" and tt2 == "[]": skip = 1
	elif tt1 == "allowed_principal" and tt2 == "[]": skip = 1
	elif tt1 == "network_load_balancer_arns":
		t1 = fixtf.deref_elb_arn_array(t1, tt1, tt2)
	return skip, t1, flag1, flag2


def aws_vpn_connection(t1, tt1, tt2, flag1, flag2):
	skip = 0
	if tt1.startswith("tunnel") and tt2 == "0": skip = 1
	# enable_acceleration / tunnel_bandwidth are only valid for transit-gateway
	# VPNs; drop their defaults so vpn_gateway_id (VGW) connections validate.
	elif tt1 == "enable_acceleration" and tt2 == "false": skip = 1
	elif tt1 == "tunnel_bandwidth" and tt2 == "standard": skip = 1
	return skip, t1, flag1, flag2


def aws_verifiedaccess_instance(t1, tt1, tt2, flag1, flag2):
	skip = 0
	if tt1 == "region":
		t1 = t1 + "\n lifecycle {\n   ignore_changes = [name_servers]\n}\n"
	return skip, t1, flag1, flag2


def aws_verifiedaccess_trust_provider(t1, tt1, tt2, flag1, flag2):
	skip = 0
	if tt1 == "description":
		t1 = t1 + "\n lifecycle {\n   ignore_changes = [oidc_options[0].client_secret]\n}\n"
	if tt1 == "client_secret":
		if "null" in tt2:
			t1 = tt1 + ' = "PLACEHOLDER_UPDATE_MANUALLY" # TODO: Update with actual secret\n'
			common.log_warning("WARNING: client_secret for %s must be manually updated", flag2)
	return skip, t1, flag1, flag2


# ============================================================================
# Magic method for backward compatibility with getattr()
# ============================================================================

def __getattr__(name):
	"""
	Dynamically provide default handler for resources without custom logic.
	
	This allows getattr(module, 'aws_ami') to work even if aws_ami function
	doesn't exist, by returning the default handler.
	
	All simple EC2 resources (104 resources) automatically use this:
	aws_ami, aws_ami_copy, aws_ami_from_instance, aws_customer_gateway,
	aws_flow_log, aws_internet_gateway, aws_volume_attachment, etc.
	"""
	if name.startswith('aws_'):
		return BaseResourceHandler.default_handler
	raise AttributeError(f"module 'fixtf_ec2' has no attribute '{name}'")


log.debug(f"EC2 handlers: 24 custom functions + __getattr__ for 104 simple resources")


def aws_vpc_encryption_control(t1, tt1, tt2, flag1, flag2):
    skip = 0
    
    # Set default exclusion fields explicitly instead of skipping
    if tt1 in ["egress_only_internet_gateway_exclusion", "elastic_file_system_exclusion", 
               "internet_gateway_exclusion", "lambda_exclusion", "nat_gateway_exclusion",
               "virtual_private_gateway_exclusion", "vpc_lattice_exclusion", "vpc_peering_exclusion"]:
        if tt2 == "null":
            t1 = tt1 + " = \"disable\"\n"
    
    # Skip computed fields
    if tt1 in ["state", "state_message", "resource_exclusions"]:
        skip = 1
    
    return skip, t1, flag1, flag2
