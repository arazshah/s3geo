"""Validated product policy. Secrets and infrastructure trust stay in deployment."""
from typing import Literal, Annotated
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

class Policy(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
class StoragePolicy(Policy):
    quota_bytes:int=Field(default=1073741824,ge=1048576,le=1099511627776)
    max_upload_bytes:int=Field(default=104857600,ge=1024,le=104857600)
    retention_days:int=Field(default=30,ge=1,le=3650)
class ExecutionPolicy(Policy):
    timeout_seconds:int=Field(default=120,ge=1,le=600)
    llm_enabled:bool=False
    # UTC daily requests per authenticated user, including previews/repairs/tests.
    model_requests_per_day:int=Field(default=100,ge=0,le=10000)
    model:str=Field(default='gpt-4o-mini',min_length=1,max_length=100,pattern=r'^[A-Za-z0-9][A-Za-z0-9_.-]*(?:/[A-Za-z0-9][A-Za-z0-9_.-]*)*(?::[A-Za-z0-9][A-Za-z0-9_.-]*)?$')
    max_queued_per_user:int=Field(default=10,ge=1,le=100)
class CapabilitiesPolicy(Policy):
    enabled:list[Literal['area_perimeter','buffer','centroid','validate_geometry','planned']]=Field(default_factory=lambda:['area_perimeter','buffer','centroid','validate_geometry','planned'],max_length=5)
    disabled_capabilities:list[Annotated[str,StringConstraints(pattern=r'^[A-Za-z][A-Za-z0-9_.-]{0,127}$')]]=Field(default_factory=list,max_length=200)

class MCPPolicy(Policy):
    enabled:bool=True
    allow_analysis:bool=True
class ConnectorsPolicy(Policy):
    # No external connectors have an enforceable sandbox in this release.
    external_enabled:Literal[False]=False
class WebsitePolicy(Policy):
    announcement:str=Field(default='',max_length=500)
    maintenance_notice:str=Field(default='',max_length=500)
SCHEMAS={'storage':StoragePolicy,'execution':ExecutionPolicy,'capabilities':CapabilitiesPolicy,'mcp':MCPPolicy,'connectors':ConnectorsPolicy,'website':WebsitePolicy}
MODES={'storage':'next_job','execution':'next_job','capabilities':'next_job','mcp':'immediate','connectors':'deployment_required','website':'immediate'}
def validate_section(section,value):
    if section not in SCHEMAS:raise ValueError('Unknown settings section')
    return SCHEMAS[section].model_validate(value).model_dump()
def effective_section(store,section):
    """Current validated global policy; callers snapshot next_job settings at submission."""
    with store.connection() as c:
        row=c.execute('SELECT value FROM admin_settings WHERE section=%s ORDER BY revision DESC LIMIT 1',(section,)).fetchone()
    return validate_section(section,row['value'] if row else {})
