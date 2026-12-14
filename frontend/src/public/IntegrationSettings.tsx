import { useEffect, useState } from 'react';
import { request } from './api';
type Integration = {section:string;revision:number;value:Record<string,string|number|boolean>;configured_secrets:string[];status:string};
const definitions = {
  llm: [['base_url','API base URL','url'],['model','Model','text'],['api_key','API key','password']],
  s3: [['endpoint_url','S3 endpoint URL','url'],['bucket','Bucket','text'],['region','Region','text'],['access_key_id','Access key','password'],['secret_access_key','Secret key','password']],
  smtp: [['host','SMTP host','text'],['port','Port','number'],['username','Username','text'],['password','Password','password'],['from_email','Sender email','email']],
};
export default function IntegrationSettings({section,csrf,owner}:{section:'llm'|'smtp'|'s3';csrf:string;owner:boolean}) {
  const [revision,setRevision]=useState(0),[values,setValues]=useState<Record<string,string|number|boolean>>({}),[configured,setConfigured]=useState<string[]>([]),[reason,setReason]=useState(''),[error,setError]=useState(''),[status,setStatus]=useState(''),[busy,setBusy]=useState(false);
  useEffect(()=>{let active=true;request<Integration[]>('/admin/integrations').then(rows=>{const row=rows.find(x=>x.section===section);if(active&&row){setRevision(row.revision);setValues(row.value);setConfigured(row.configured_secrets);setStatus(row.status);}}).catch(e=>{if(active)setError(e.message);}).finally(()=>{if(active)setBusy(false);});return()=>{active=false;};},[section]);
  async function save(event:React.FormEvent){event.preventDefault();setBusy(true);setError('');try{
    const value={...values};if(section==='smtp'){value.port=Number(value.port||587);value.starttls=value.starttls!==false;}
    const row=await request<Integration>('/admin/integrations/'+section,'PUT',{expected_revision:revision,value,reason},csrf);
    setRevision(row.revision);setValues(row.value);setConfigured(row.configured_secrets);setStatus(row.status);setReason('');
  }catch(e){setError((e as Error).message);}finally{setBusy(false);}}
  async function testConnection(){setBusy(true);setError('');try{
    const result=await request<{ok:boolean;status?:string}>('/admin/integrations/'+section+'/test','POST',{reason:reason||'Owner requested connection test'},csrf);
    setStatus(result.status||'Connection verified');
  }catch(e){setError((e as Error).message);}finally{setBusy(false);}}
  async function syncIdentity(){setBusy(true);setError('');try{
    const result=await request<{status:string}>('/admin/integrations/smtp/sync','POST',{expected_revision:revision,value:{},reason:reason||'Owner requested identity SMTP synchronization'},csrf);
    setStatus(result.status);
  }catch(e){setError((e as Error).message);}finally{setBusy(false);}}
  return <form className="public-panel" onSubmit={save}>
    <h2>{section==='llm'?'Central model provider':section==='smtp'?'Email delivery':'Private object storage'}</h2>
    <p>Saved credentials are encrypted and never returned. Leave a password or key blank to keep its current value. Re-enter credentials when changing a server address.</p>
    <p>{section==='smtp'?'Save SMTP, then apply the saved revision to sign-in email. A server identity service must be bootstrapped first. Synchronization does not verify message delivery.':section==='s3'?'New files use the latest saved profile. Existing files retain their original profile. Existing deployment profiles must remain available until migrated.':'Provider settings apply on the next planning request. Model execution and per-user usage limits are managed separately.'}</p>
    {error&&<p role="alert">{error}</p>}
    <p role="status">{status.replaceAll('_',' ')}</p>
    {definitions[section].map(([key,label,type])=><label key={key}>{label}
      <input type={type} autoComplete={type==='password'?'new-password':'off'} value={String(values[key]??'')} disabled={!owner||busy} onChange={event=>setValues({...values,[key]:event.target.value})} />
      {configured.includes(key)&&<span>Saved securely</span>}
    </label>)}
    {section==='smtp'&&<label><input type="checkbox" checked={values.starttls!==false} disabled={!owner||busy} onChange={e=>setValues({...values,starttls:e.target.checked})}/>Require STARTTLS</label>}
    <label>Reason for audit<input required minLength={3} maxLength={500} value={reason} disabled={!owner||busy} onChange={e=>setReason(e.target.value)}/></label>
    <button disabled={!owner||busy} type="submit">Save encrypted settings</button>
    <button type="button" disabled={!owner||busy||revision===0} onClick={testConnection}>Test saved connection</button>
    {section==='smtp'&&<button type="button" disabled={!owner||busy||revision===0} onClick={syncIdentity}>Apply saved SMTP to sign-in email</button>}
    {!owner&&<p>Only the platform owner can manage credentials.</p>}
  </form>;
}
