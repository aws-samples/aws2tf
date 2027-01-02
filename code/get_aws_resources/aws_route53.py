import common
from common import log_warning
import logging
log = logging.getLogger('aws2tf')
import boto3
import context
import inspect

def get_aws_route53_zone(type, id, clfn, descfn, topkey, key, filterid):
    if context.debug:
        log.debug("--> In "+str(inspect.currentframe().f_code.co_name)+" doing " + type + ' with id ' + str(id) +
              " clfn="+clfn+" descfn="+descfn+" topkey="+topkey+" key="+key+" filterid="+filterid)
    try:
        response = []
        client = boto3.client(clfn)
        if id is None:
            paginator = client.get_paginator(descfn)
            for page in paginator.paginate():
                response = response + page[topkey]
            if response == []:
                log.debug("Empty response for "+type+ " id="+str(id)+" returning")
                return True
            for j in response:
                common.write_import(type,j[key],None)
                common.add_dependancy("aws_route53_record",j[key])

        else:
            response = client.get_hosted_zone(Id=id)
            if response['HostedZone'] == []:
                log.debug("Empty response for "+type+ " id="+str(id)+" returning")
                return True
            j=response['HostedZone']
            common.write_import(type,j[key],None)
            common.add_dependancy("aws_route53_record",j[key])

    except Exception as e:
        common.handle_error(e,str(inspect.currentframe().f_code.co_name),clfn,descfn,topkey,id)

    return True


def get_aws_route53_record(type, id, clfn, descfn, topkey, key, filterid):
    if context.debug:
        log.debug("--> In "+str(inspect.currentframe().f_code.co_name)+" doing " + type + ' with id ' + str(id) +
              " clfn="+clfn+" descfn="+descfn+" topkey="+topkey+" key="+key+" filterid="+filterid)
    try:
        response = []
        client = boto3.client(clfn)
        if id is None:
            log_warning("WARNING: No id or invalid provided for "+type)
        else:
            rkey=type+"."+id
            context.rproc[rkey]=True
            if id.startswith("/hostedzone/"): id=id.split("/")[2]
            # Records in a zone linked to Cloud Map are created/deleted by Cloud Map as
            # instances register, and can only be changed by that service - skip them.
            zone = client.get_hosted_zone(Id=id)['HostedZone']
            linked = zone.get('LinkedService', {}).get('ServicePrincipal', '')
            if linked == "servicediscovery.amazonaws.com":
                log.info("Skipping "+type+" in hosted zone "+id+" ("+zone.get('Name','')+") - records are managed by AWS Cloud Map")
                return True
            paginator = client.get_paginator(descfn)
            for page in paginator.paginate(HostedZoneId=id):
                response = response + page[topkey]
            if response == []:
                log.debug("Empty response for "+type+ " id="+str(id)+" returning")
                return True
            for j in response:
                r53name=j['Name']
                r53type=j['Type']
                if r53name.endswith("."): r53name=r53name[:-1]
                if r53type=="A":
                    import_id = id+"_"+r53name+"_"+r53type
                    import_id = import_id.replace("\\052", "*")
                    resource_name = id+"_"+r53name.replace("*", "star").replace("\\052", "star")+"_"+r53type
                    # routing-policy records (weighted, latency, failover, geo, multivalue)
                    # import as ZONEID_NAME_TYPE_SETIDENTIFIER
                    if 'SetIdentifier' in j:
                        import_id = import_id+"_"+j['SetIdentifier']
                        resource_name = resource_name+"_"+j['SetIdentifier']

                    common.write_import(type, import_id, resource_name)

    except Exception as e:
        common.handle_error(e,str(inspect.currentframe().f_code.co_name),clfn,descfn,topkey,id)

    return True