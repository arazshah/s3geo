"""Shared, quota-reserved dataset ingestion for browser and workbench contracts."""
import tempfile
from pathlib import Path
from fastapi import HTTPException
from s3geo_public.storage import StorageService
from s3geo_public.dataset_formats import inspect_dataset
from s3geo_public.store import QuotaExceeded

def upload_dataset(settings,store,project_id,file,user,raster=False):
    from s3geo_public.resources import require_scope,public_dataset
    owner=lambda principal:str(principal.user_id)
    storage=StorageService(settings)
    require_scope(user,'analysis:run');store.resource(owner(user),project_id,'project')
    extension=Path(file.filename or '').suffix.lower()
    allowed=('.tif','.tiff') if raster else ('.json','.geojson','.csv','.gpkg','.zip')
    if extension not in allowed:raise HTTPException(415,'Unsupported upload format')
    from s3geo_public.admin_settings import effective_section
    policy=effective_section(store,'storage');maximum=min(policy['max_upload_bytes'],100*1024*1024)
    with store.connection() as c:
        override=c.execute('SELECT quota_bytes FROM users WHERE id=%s',(owner(user),)).fetchone()['quota_bytes']
        quota=min(policy['quota_bytes'],override) if override is not None else policy['quota_bytes']
        used=c.execute("SELECT coalesce(sum(bytes),0) AS bytes FROM reservations WHERE owner_id=%s AND state IN ('pending','committed')",(owner(user),)).fetchone()['bytes']
    budget=min(maximum,max(0,quota-used))
    if not budget:raise QuotaExceeded()
    # reserve() serializes owner allocations and rechecks quota after this estimate.
    reservation=store.reserve(owner(user),budget,limit=quota)
    saved=None;created=False;persist_attempted=False
    try:
        with tempfile.TemporaryDirectory(prefix='s3geo-upload-') as workspace:
            path=Path(workspace)/('input'+extension);size=0
            with path.open('xb') as target:
                while chunk:=file.file.read(1024*1024):
                    size+=len(chunk)
                    if size>budget:
                        if budget<maximum:raise QuotaExceeded()
                        raise HTTPException(413,'Upload exceeds the file size limit')
                    target.write(chunk)
            info=inspect_dataset(path,extension,raster)
            saved=storage.prepare(owner(user),path,suffix=extension)
            from psycopg.types.json import Jsonb
            with store.connection() as c:c.execute('UPDATE reservations SET object_metadata=%s WHERE id=%s',(Jsonb([saved]),reservation))
            persist_attempted=True
            saved=storage.persist(owner(user),path,prepared=saved)
            info.update(saved);info.update(name=Path(file.filename or 'dataset').name,reservation_id=str(reservation))
            resource=store.create_resource(owner(user),'dataset',info,str(project_id));created=True
            with store.connection() as c:c.execute("UPDATE reservations SET bytes=%s,state='committed' WHERE id=%s",(size,reservation))
            return public_dataset(resource)
    except Exception:
        # Keep quota reserved if durable metadata exists or object deletion fails.
        if not created and (saved is not None or not persist_attempted):
            if saved:storage.delete(owner(user),saved)
            store.reservation_state(reservation,'released')
        raise
    finally:file.file.close()

