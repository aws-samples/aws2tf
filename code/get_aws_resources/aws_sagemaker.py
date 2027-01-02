import common
from common import log_warning
import logging
log = logging.getLogger('aws2tf')
import boto3
import context
import os
import sys
import inspect
# Domains the Terraform provider cannot represent (subnet_ids and vpc_id are required,
# but SageMaker Unified Studio "PublicInternetOnly" domains have neither).
# Cached so user profiles, apps and spaces of a skipped domain are skipped too.
_domain_skip = {}
def _sagemaker_domain_skipped(client, did):
    if did not in _domain_skip:
        d = client.describe_domain(DomainId=did)
        skip = not d.get('SubnetIds') or not d.get('VpcId')
        if skip:
            log.info("Skipping aws_sagemaker_domain "+did+" ("+d.get('DomainName','')+
                     ") and its user profiles, apps and spaces - domain has no VPC/subnets, which the Terraform resource requires")
        _domain_skip[did] = skip
    return _domain_skip[did]
def _sagemaker_space_unsupported_fs(space):
    # the Terraform schema only supports efs_file_system in custom_file_system
    for fs in space.get('SpaceSettings', {}).get('CustomFileSystems', []):
        if 'EfsFileSystem' not in fs:
            return [k for k in fs.keys()]
    return None


def get_aws_sagemaker_domain(type, id, clfn, descfn, topkey, key, filterid):
    if context.debug:
        log.debug("--> In get_aws_sagemaker_domain  doing " + type + ' with id ' + str(id) +
              " clfn="+clfn+" descfn="+descfn+" topkey="+topkey+" key="+key+" filterid="+filterid)
    try:
        response = []
        client = boto3.client(clfn)
        if id is None:
            # calls list_secrets
            response = client.list_domains()
            if response[topkey] == []:
                if context.debug: log.debug("Empty response for "+type + " id="+str(id)+" returning")

                return True
            for j in response[topkey]:
                did = j['DomainId']
                if _sagemaker_domain_skipped(client, did): continue
                common.write_import(type, did, None)
                common.add_dependancy("aws_sagemaker_user_profile", did)
                common.add_dependancy("aws_sagemaker_app", did)
        else:
            if id.startswith("d-"):
                j = client.describe_domain(DomainId=id)
                did = j['DomainId']
                if _sagemaker_domain_skipped(client, did): return True
                common.write_import(type, did, None)
                common.add_dependancy("aws_sagemaker_user_profile", did)
                common.add_dependancy("aws_sagemaker_app", did)

    except Exception as e:
        common.handle_error(
            e, str(inspect.currentframe().f_code.co_name), clfn, descfn, topkey, id)

    return True


def get_aws_sagemaker_notebook_instance(type, id, clfn, descfn, topkey, key, filterid):
    if context.debug:
        log.debug("--> In get_aws_sagemaker_notebook_instance  doing " + type + ' with id ' + str(id) +
              " clfn="+clfn+" descfn="+descfn+" topkey="+topkey+" key="+key+" filterid="+filterid)

    try:
        response = []
        client = boto3.client(clfn)
        if id is None:
            # calls list_secrets
            paginator = client.get_paginator('list_notebook_instances')
            for page in paginator.paginate():
                response = response + page[topkey]
            if response == []:
                if context.debug: log.debug("Empty response for "+type + " id="+str(id)+" returning")
                return True
            for j in response:
                common.write_import(type, j[key], None)

        else:
            response = client.describe_notebook_instance(
                NotebookInstanceName=id)
            if response == []:
                if context.debug: log.debug("Empty response for "+type + " id="+str(id)+" returning")
                return True
            j = response
            common.write_import(type, j[key], None)

    except Exception as e:
        common.handle_error(
            e, str(inspect.currentframe().f_code.co_name), clfn, descfn, topkey, id)

    return True


def get_aws_sagemaker_user_profile(type, id, clfn, descfn, topkey, key, filterid):
    if context.debug:
        log.debug("--> In get_aws_sagemaker_notebook_instance  doing " + type + ' with id ' + str(id) +
              " clfn="+clfn+" descfn="+descfn+" topkey="+topkey+" key="+key+" filterid="+filterid)

    try:
        response = []
        client = boto3.client(clfn)
        if id is None:
            # calls list_secrets
            paginator = client.get_paginator(descfn)
            for page in paginator.paginate():
                response = response + page[topkey]
            if response == []:
                if context.debug: log.debug("Empty response for "+type + " id="+str(id)+" returning")
                return True
            for j in response:
                if _sagemaker_domain_skipped(client, j['DomainId']): continue
                k = client.describe_user_profile(
                    DomainId=j['DomainId'], UserProfileName=j['UserProfileName'])
                common.write_import(type, k['UserProfileArn'], None)

        elif id.startswith("d-"):
            paginator = client.get_paginator(descfn)
            for page in paginator.paginate(DomainIdEquals=id):
                response = response + page[topkey]
            if response == []:
                if context.debug: log.debug("Empty response for "+type + " id="+str(id)+" returning")
                pkey = "aws_sagemaker_user_profile."+id
                context.rproc[pkey] = True
                return True
            for j in response:
                if _sagemaker_domain_skipped(client, j['DomainId']): continue
                k = client.describe_user_profile(
                    DomainId=j['DomainId'], UserProfileName=j['UserProfileName'])
                common.write_import(type, k['UserProfileArn'], None)
            pkey = "aws_sagemaker_user_profile."+id
            context.rproc[pkey] = True

        else:
            if "/" in id:
                id0 = id.split("/")[0]
                id1 = id.split("/")[1]
                if _sagemaker_domain_skipped(client, id0): return True
                response = client.describe_user_profile(
                    DomainId=id0, UserProfileName=id1)
                if response == []:
                    if context.debug: log.debug("Empty response for "+type +
                          " id="+str(id)+" returning")
                    return True
                j = response
                common.write_import(type, j['UserProfileArn'], None)
                pkey = "aws_sagemaker_user_profile."+id0
                context.rproc[pkey] = True

    except Exception as e:
        common.handle_error(
            e, str(inspect.currentframe().f_code.co_name), clfn, descfn, topkey, id)

    return True


def get_aws_sagemaker_app(type, id, clfn, descfn, topkey, key, filterid):
    if context.debug:
        log.debug("--> In get_aws_sagemaker_notebook_instance  doing " + type + ' with id ' + str(id) +
              " clfn="+clfn+" descfn="+descfn+" topkey="+topkey+" key="+key+" filterid="+filterid)

    try:
        response = []
        client = boto3.client(clfn)
        if id is None:
            # calls list_secrets
            paginator = client.get_paginator(descfn)
            for page in paginator.paginate():
                response = response + page[topkey]
            if response == []:
                if context.debug: log.debug("Empty response for "+type + " id="+str(id)+" returning")
                return True
        elif id.startswith("d-"):
            paginator = client.get_paginator(descfn)
            for page in paginator.paginate(DomainIdEquals=id):
                response = response + page[topkey]
            if response == []:
                if context.debug: log.debug("Empty response for "+type + " id="+str(id)+" returning")
                pkey="aws_sagemaker_app."+id
                context.rproc[pkey]=True
                return True


        else:
            log_warning("WARNING: must pass doamin id as parameter")
            return True

        for j in response:
            did = j['DomainId']
            if _sagemaker_domain_skipped(client, did): continue
            appt = j['AppType']
            appn = j['AppName']
            log.debug("did=%s appn=%s", did, appn)
            if appn == "default":
                pkey="aws_sagemaker_app."+did
                context.rproc[pkey]=True
                continue
            upn = None
            spn = None
            try:
                upn = j['UserProfileName']
            except KeyError:
                upn = None

            try:
                spn = j['SpaceName']
            except KeyError:
                spn = None
            if spn is None:
                response = client.describe_app(
                    DomainId=did, AppType=appt, AppName=appn, UserProfileName=upn)
            if upn is None:
                response = client.describe_app(
                    DomainId=did, AppType=appt, AppName=appn, SpaceName=spn)
            k = response['AppArn']
            common.write_import(type, k, None)
            pkey="aws_sagemaker_app."+did
            context.rproc[pkey]=True

        

    except Exception as e:
        common.handle_error(
            e, str(inspect.currentframe().f_code.co_name), clfn, descfn, topkey, id)

    return True


def get_aws_sagemaker_project(type, id, clfn, descfn, topkey, key, filterid):
    if context.debug:
        log.debug("--> In get_aws_sagemaker_project  doing " + type + ' with id ' + str(id) +
              " clfn="+clfn+" descfn="+descfn+" topkey="+topkey+" key="+key+" filterid="+filterid)

    try:
        response = []
        client = boto3.client(clfn)
        if id is None:
            # calls list_secrets
            response = client.list_projects()
            if response[topkey] == []:
                if context.debug: log.debug("Empty response for "+type + " id="+str(id)+" returning")
                return True
            for j in response[topkey]:
                if j['ProjectStatus'] == "CreateCompleted":
                    common.write_import(type, j[key], None)

        else:
            response = client.describe_project(ProjectName=id)
            if response == []:
                if context.debug: log.debug("Empty response for "+type + " id="+str(id)+" returning")
                return True
            j = response
            if j['ProjectStatus'] == "CreateCompleted":
                common.write_import(type, j[key], None)

    except Exception as e:
        common.handle_error(
            e, str(inspect.currentframe().f_code.co_name), clfn, descfn, topkey, id)

    return True


def get_aws_sagemaker_space(type, id, clfn, descfn, topkey, key, filterid):
    if context.debug:
        log.debug("--> In get_aws_sagemaker_project  doing " + type + ' with id ' + str(id) +
              " clfn="+clfn+" descfn="+descfn+" topkey="+topkey+" key="+key+" filterid="+filterid)

    try:
        response = []
        client = boto3.client(clfn)
        if id is None:
            # calls list_secrets
            response = client.list_spaces()
        else:
            if id.startswith("d-"):
                response = client.list_domains(DomainIdEquals=id)
            else:
                response = client.list_spaces(SpaceNameContains=id)
        if response[topkey] == []:
            if context.debug: log.debug("Empty response for "+type + " id="+str(id)+" returning")
            return True
        for j in response[topkey]:
            spn = j['SpaceName']
            did = j['DomainId']
            if _sagemaker_domain_skipped(client, did): continue
            response2 = client.describe_space(DomainId=did, SpaceName=spn)
            badfs = _sagemaker_space_unsupported_fs(response2)
            if badfs:
                log.info("Skipping aws_sagemaker_space "+did+"/"+spn+" - custom file system type "+
                         ",".join(badfs)+" is not supported by the Terraform resource (only EFS)")
                continue
            sparn = response2['SpaceArn']
            if sparn == "":
                if context.debug: log.debug("Empty response for "+type + " id="+str(id)+" returning")
                return True
            common.write_import(type, sparn, None)

    except Exception as e:
        common.handle_error(
            e, str(inspect.currentframe().f_code.co_name), clfn, descfn, topkey, id)

    return True



def get_aws_sagemaker_image(type, id, clfn, descfn, topkey, key, filterid):
    if context.debug:
        log.debug("--> In get_aws_sagemaker_image_version  doing " + type + ' with id ' + str(id) +
              " clfn="+clfn+" descfn="+descfn+" topkey="+topkey+" key="+key+" filterid="+filterid)
    try:
        response = []
        client = boto3.client(clfn)
        if id is None:
            paginator = client.get_paginator(descfn)
            for page in paginator.paginate():
                response = response + page[topkey]
            if response == []:
                if context.debug: log.debug("Empty response for "+type + " id="+str(id)+" returning")
                return True
            for j in response:
                common.write_import(type, j[key], None)# calls list_secrets
                common.add_dependancy("aws_sagemaker_image_version",j[key])
            
        else:
            response = client.describe_image(ImageName=id)
            if response == []:
                if context.debug: log.debug("Empty response for "+type + " id="+str(id)+" returning")
                pkey="aws_sagemaker_image_version."+id
                common.write_import(type, id, None)
                context.rproc[pkey]=True
            j=response[key]
            common.write_import(type, j, None)# calls list_secrets
            common.add_dependancy("aws_sagemaker_image_version",j)


    except Exception as e:
        common.handle_error(e, str(inspect.currentframe().f_code.co_name), clfn, descfn, topkey, id)

    return True


def get_aws_sagemaker_image_version(type, id, clfn, descfn, topkey, key, filterid):
    if context.debug:
        log.debug("--> In get_aws_sagemaker_image_version  doing " + type + ' with id ' + str(id) +
              " clfn="+clfn+" descfn="+descfn+" topkey="+topkey+" key="+key+" filterid="+filterid)
    try:
        response = []
        client = boto3.client(clfn)
        if id is None:
            # calls list_secrets
            log_warning("WARNING: Must pass image id as parameter")
        else:
            response = client.list_image_versions(ImageName=id)
            if response == []:
                if context.debug: log.debug("Empty response for "+type + " id="+str(id)+" returning")
                return True
            pkey="aws_sagemaker_image_version."+id
            for j in response[topkey]:
                if j['ImageVersionStatus']=="CREATED":
                    iv=j['Version']
                    theid=id+","+str(iv)
                    common.write_import(type, theid, None)
            context.rproc[pkey]=True

    except Exception as e:
        common.handle_error(e, str(inspect.currentframe().f_code.co_name), clfn, descfn, topkey, id)

    return True


def get_aws_sagemaker_servicecatalog_portfolio_status(type, id, clfn, descfn, topkey, key, filterid):
    try:
        from botocore.config import Config
        config = Config(retries = {'max_attempts': 10,'mode': 'standard'})
        client = boto3.client(clfn, config=config)
        
        # This is a regional singleton - always use the region as the ID
        region = context.region if hasattr(context, 'region') else 'us-east-1'
        common.write_import(type, region, None)
    except Exception as e:
        common.handle_error(e, str(inspect.currentframe().f_code.co_name), clfn, descfn, topkey, id)
    return True
