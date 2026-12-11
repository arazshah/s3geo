"""Public product inventory and authorized input validation for the workbench."""
from uuid import UUID
from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,Field,ConfigDict
from s3geo_public.resources import require_scope,compatible_datasets
from s3geo_public.store import NotFound
from s3geo_public.admin_settings import effective_section,validate_section
from s3geo_public.planning import capability_inventory

class Preview(BaseModel):
    model_config=ConfigDict(extra='forbid')
    project_id:UUID
    dataset_ids:list[UUID]=Field(default_factory=list,max_length=20)
    query:str=Field(min_length=1,max_length=10000)
    operation:str='planned'
    distance_m:float|None=Field(default=None,gt=0,le=100000)

def routes(settings,store,principal):
    router=APIRouter(prefix='/api/v1')
    def policy(section):
        return effective_section(store,section) if store else validate_section(section,{})
    @router.get('/capabilities')
    def capabilities():
        denied=set(policy('capabilities')['disabled_capabilities'])
        return {'core_version':settings.core_version,
                'capabilities':[c for c in capability_inventory() if c['name'] not in denied],
                'operations':policy('capabilities')['enabled'],
                'planned_enabled':bool(settings.llm_api_key and policy('execution')['llm_enabled'])}
    @router.get('/site')
    def site():return policy('website')
    @router.post('/planner/intent')
    def preview(body:Preview,user=Depends(principal)):
        require_scope(user,'analysis:preview')
        owner=str(user.user_id);store.resource(owner,body.project_id,'project')
        datasets=[]
        for id in body.dataset_ids:
            row=store.resource(owner,id,'dataset')
            if str(row['project_id'])!=str(body.project_id):raise NotFound()
            datasets.append(row)
        enabled=body.operation in policy('capabilities')['enabled']
        if body.operation=='planned':
            enabled=enabled and bool(settings.llm_api_key and policy('execution')['llm_enabled'])
            valid=bool(datasets)
        else:valid=len(datasets)==1 and datasets[0]['data'].get('format')!='geotiff'
        valid=valid and all(row['data'].get('analyzable',True) for row in datasets)
        warnings=[]
        if not enabled:warnings.append('This operation is disabled or its provider is not configured.')
        if not valid:warnings.append('Select compatible project datasets before submitting an analysis.')
        if enabled and valid and body.operation=='planned':
            from s3geo_public.plan_preview import preview_plan
            try:
                return preview_plan(settings,store,owner,body,{section:policy(section) for section in ('execution','capabilities')})
            except ValueError:raise HTTPException(422,'The analysis plan could not be generated. Check your data and provider configuration.') from None
        return {'supported':bool(enabled and valid),'can_run':bool(enabled and valid),
                'validation_only':True,'operations':[body.operation] if enabled else [],
                'warnings':warnings,'required_inputs':[] if valid else ['project datasets'],
                'input_layers':[{'ref':'layer_'+str(i+1),'name':row['data']['name'],'kind':row['data'].get('kind','vector')} for i,row in enumerate(datasets)]}
    return router
