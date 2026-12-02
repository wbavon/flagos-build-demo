"""Prepare platform contracts without contacting a service."""
import json
from pathlib import Path

def svt_request(artifact, image_ref, plan_id, test_commit):
    if '@sha256:' not in image_ref:
        raise ValueError('SVT requires an immutable registry manifest reference')
    return {'method':'POST','path':f'/api/v1/plans/{plan_id}/execute',
            'body':{'skip_preflight':False,'dispatch':{'base_image':image_ref}},
            'correlation':{'artifact_set_id':artifact['artifact_set_id'],
                           'test_repo_commit':test_commit,
                           'note':'correlation sidecar; not an existing SVT API field'}}

def buildinfo(artifact, lock):
    return {'schema':'demo-buildinfo-1','artifact_set_id':artifact['artifact_set_id'],
            'lock_id':artifact['lock_id'],'profile':artifact['profile'],
            'image_config_id':artifact['image_config_id'],
            'components':lock['components'],'artifacts':artifact['files'],
            'publication':'sandbox-local-only'}
