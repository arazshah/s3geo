import json
from uuid import UUID
from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from s3geo_public.resources import Submission,require_scope,public_dataset,job_public

SCOPES={'list_projects':'projects:read','list_datasets':'datasets:read','describe_dataset':'datasets:read',
        'preview_analysis':'analysis:preview','run_analysis':'analysis:run','get_analysis_status':'results:read','get_analysis_results':'results:read'}

class ToolService:
    def __init__(self,store):self.store=store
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
            for ds in payload['dataset_ids']:
                row=self.store.resource(owner,ds,'dataset')
                if str(row['project_id'])!=payload['project_id']:
                    from s3geo_public.store import NotFound
                    raise NotFound()
            valid=len(payload['dataset_ids'])==1
            if name=='preview_analysis':
                result={'can_run':valid,'warnings':[] if valid else ['این نسخه به یک لایهٔ GeoJSON نیاز دارد'],
                    'validation_only':True,'query':submission.query}
            else:
                if not valid:raise HTTPException(422,'یک لایهٔ GeoJSON انتخاب کنید')
                result=job_public(self.store.submit(owner,payload))
        else:
            job=self.store.job(owner,str(UUID(args['job_id'])))
            if name=='get_analysis_status':result=job_public(job)
            else:
                if job['status']!='succeeded':raise HTTPException(409,'نتیجه آماده نیست')
                result=job['result']
        result=jsonable_encoder(result)
        if len(json.dumps(result,ensure_ascii=False).encode())>256*1024:
            raise HTTPException(413,'برای دریافت خروجی کامل از صفحهٔ نتیجه استفاده کنید')
        return result
