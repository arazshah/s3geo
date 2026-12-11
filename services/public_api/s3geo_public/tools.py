import json
from uuid import UUID
from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from s3geo_public.resources import Submission,require_scope,public_dataset,job_public,public_result,compatible_datasets

SCOPES={'list_projects':'projects:read','list_datasets':'datasets:read','describe_dataset':'datasets:read',
        'preview_analysis':'analysis:preview','run_analysis':'analysis:run','get_analysis_status':'results:read','get_analysis_results':'results:read'}

class ToolService:
    def __init__(self,store,settings=None):self.store=store;self.settings=settings
    def call(self,user,name,args):
        if name not in SCOPES:raise ValueError('unknown_tool')
        require_scope(user,SCOPES[name]);owner=str(user.user_id)
        if name=='list_projects':
            limit=max(1,min(int(args.get('limit',50)),100));offset=max(0,int(args.get('cursor') or 0))
            items=self.store.list_resources(owner,'project',limit=limit,offset=offset)
            result={'items':items,'next_cursor':str(offset+limit) if len(items)==limit else None}
        elif name=='list_datasets':
            id=str(UUID(args['project_id']));self.store.resource(owner,id,'project')
            limit=max(1,min(int(args.get('limit',50)),100));offset=max(0,int(args.get('cursor') or 0))
            items=self.store.list_resources(owner,'dataset',id,limit,offset)
            result={'items':[public_dataset(r) for r in items],'next_cursor':str(offset+limit) if len(items)==limit else None}
        elif name=='describe_dataset':
            result=public_dataset(self.store.resource(owner,str(UUID(args['dataset_id'])),'dataset'))
        elif name in ('preview_analysis','run_analysis'):
            submission=Submission.model_validate(dict(args,idempotency_key=args.get('idempotency_key','preview')))
            payload=submission.model_dump(mode='json')
            self.store.resource(owner,payload['project_id'],'project')
            rows=[]
            for ds in payload['dataset_ids']:
                row=self.store.resource(owner,ds,'dataset')
                rows.append(row)
                if str(row['project_id'])!=payload['project_id']:
                    from s3geo_public.store import NotFound
                    raise NotFound()
            compatible_datasets(submission,rows)
            valid=bool(payload['dataset_ids']) if submission.operation=='planned' else len(payload['dataset_ids'])==1
            if submission.operation=='planned':
                from s3geo_public.admin_settings import effective_section
                valid=valid and bool(self.settings and self.settings.llm_api_key and effective_section(self.store,'execution')['llm_enabled'])
            if name=='preview_analysis':
                result={'can_run':valid,'warnings':[] if valid else ['Select compatible data and configure the required analysis provider.'],
                    'validation_only':True,'query':submission.query}
                if valid and submission.operation=='planned':
                    from s3geo_public.plan_preview import preview_plan
                    result=preview_plan(self.settings,self.store,owner,submission,{section:effective_section(self.store,section) for section in ('execution','capabilities')})
            else:
                if not valid:raise HTTPException(422,'Select compatible data and configure the analysis provider')
                result=job_public(self.store.submit(owner,payload))
        else:
            job=self.store.job(owner,str(UUID(args['job_id'])))
            if name=='get_analysis_status':result=job_public(job)
            else:
                if job['status']!='succeeded':raise HTTPException(409,'Result is not ready')
                result=public_result(job['result'])
        result=jsonable_encoder(result)
        if len(json.dumps(result,ensure_ascii=False).encode())>256*1024:
            raise HTTPException(413,'Use the result page to download the complete output')
        return result
