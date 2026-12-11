import { useEffect, useState } from 'react';
import './public.css';

type Me={user_id:string;csrf_token:string;scopes:string[]};
type Resource={id:string;data:{name:string;feature_count?:number}};
type Job={id:string;status:string;error_code?:string};
type Key={id:string;name:string;expires_at:string;revoked_at?:string};
const ENDPOINT='https://mcp.s3geo.com/mcp';
const SCOPES=['projects:read','datasets:read','analysis:preview','analysis:run','results:read'];

async function request<T>(path:string,method='GET',body?:unknown,csrf?:string):Promise<T>{
 const headers:Record<string,string>={};
 if(csrf)headers['X-CSRF-Token']=csrf;
 if(body && !(body instanceof FormData))headers['Content-Type']='application/json';
 const response=await fetch('/api/v1'+path,{method,credentials:'same-origin',headers,
  body:body instanceof FormData?body:body?JSON.stringify(body):undefined});
 if(!response.ok){if(response.status===401)throw new Error('نشست پایان یافته است؛ دوباره وارد شوید.');
  if(response.status===429)throw new Error('سهمیه یا ظرفیت موقت تکمیل است؛ کمی بعد تلاش کنید.');
  if(response.status===413)throw new Error('حجم داده بیش از حد مجاز است.');
  if(response.status===403)throw new Error('مجوز انجام این کار را ندارید.');
  throw new Error('درخواست انجام نشد. ورودی و دسترسی خود را بررسی کنید.');}
 return response.json() as Promise<T>;
}

export default function PublicApp(){
 const [me,setMe]=useState<Me|null>(null),[loading,setLoading]=useState(true),[error,setError]=useState('');
 useEffect(()=>{let active=true;request<Me>('/auth/me').then(value=>{if(active)setMe(value);}).catch(()=>{}).finally(()=>{if(active)setLoading(false);});return()=>{active=false;};},[]);
 const path=window.location.pathname;
 async function logout(){try{await request('/auth/logout','POST',{},me?.csrf_token);setMe(null);window.location.assign('/');}catch(e){setError(String(e));}}
 return <div className="public-shell" dir="rtl"><header className="public-header"><a href="/" className="wordmark" aria-label="S3Geo صفحه اصلی">S3Geo<span>سامانهٔ هوشمند مکانی</span></a><nav aria-label="ناوبری اصلی"><a href="/docs">راهنمای اتصال</a><a href="/workspace">فضای کار</a>{me?<><a href="/account">حساب</a><button onClick={logout}>خروج</button></>:<a className="primary-link" href="/api/v1/auth/login?return_to=/account">ورود</a>}</nav></header>
 <main className="public-main">{error&&<p role="alert">{error}</p>}
 {path==='/account'?<><h1>حساب و اتصال‌ها</h1>{loading?<p role="status">در حال بارگیری حساب…</p>:me?<Account me={me}/>:<Login/>}</>:
 path==='/workspace'?<><h1>فضای کار مکانی</h1>{loading?<p role="status">در حال بارگیری…</p>:me?<Workspace me={me}/>:<Login/>}</>:
 path.startsWith('/results/')?<><h1>نتیجهٔ تحلیل</h1>{loading?<p role="status">در حال بارگیری…</p>:me?<Result jobId={path.split('/')[2]}/>:<Login/>}</>:
 path==='/docs'?<Guide/>:<Landing/>}
 </main><footer className="public-footer">S3Geo · داده‌ها و خروجی‌های هر حساب فقط برای مالک آن در دسترس‌اند.</footer></div>;
}
function Login(){return <section className="public-panel"><p>برای مدیریت حساب وارد شوید.</p><a className="primary-link" href={'/api/v1/auth/login?return_to='+encodeURIComponent(window.location.pathname)}>ورود به S3Geo</a></section>;}
function Landing(){
 const [message,setMessage]=useState('');
 async function copy(){try{await navigator.clipboard.writeText(ENDPOINT);setMessage('آدرس اتصال کپی شد.');}catch{setMessage('کپی خودکار ممکن نشد؛ آدرس را از کادر انتخاب کنید.');}}
 return <><section className="public-hero"><div><p className="eyebrow">S3Geo / MCP</p><h1>تحلیل مکانی،<br/>در دستیار هوش مصنوعی شما</h1><p className="lead">دادهٔ مکانی خود را در S3Geo بارگذاری کنید و از دستیار خود بخواهید مساحت را محاسبه کند، حریم بسازد یا هندسه را بررسی کند.</p><a href="/workspace" className="primary-link">باز کردن فضای کار</a></div><aside className="endpoint-panel"><h2>یک آدرس برای اتصال</h2><label htmlFor="endpoint">آدرس سرور MCP</label><input id="endpoint" dir="ltr" readOnly value={ENDPOINT}/><button onClick={copy}>کپی آدرس اتصال</button><p role="status" aria-live="polite">{message}</p><p>در کلاینت سازگار با Streamable HTTP اضافه کنید و ورود مرورگری را تکمیل کنید.</p><a href="/docs">راهنمای اتصال و محدودیت‌ها</a></aside></section>
 <section className="public-section"><h2>از داده تا نتیجه</h2><ol className="steps"><li><strong>دادهٔ خود را آماده کنید</strong><p>یک لایهٔ GeoJSON با مختصات WGS84 در پروژهٔ خود بارگذاری کنید.</p></li><li><strong>دستیار را متصل کنید</strong><p>آدرس MCP را اضافه کنید و دسترسی‌های درخواست‌شده را تأیید کنید.</p></li><li><strong>تحلیل را درخواست کنید</strong><p>دستیار job ثبت می‌کند؛ نتیجه و خروجی قابل دریافت در حساب شما می‌ماند.</p></li></ol></section>
 <section className="public-section"><h2>یک درخواست نمونه</h2><blockquote>«با S3Geo، روی لایهٔ انتخاب‌شده حریم ۵۰۰ متری بساز و نتیجه را بده.»</blockquote><p>برای حریم، دستیار باید فاصله را در پارامتر distance_m وارد کند. نتیجه به داده، CRS و دسترسی حساب وابسته است.</p></section></>;
}
function Guide(){return <article className="public-prose"><h1>راهنمای اتصال MCP</h1><p>آدرس اتصال با صفحهٔ معرفی یک ساب‌دامین دارد و در مسیر زیر است:</p><pre dir="ltr">{ENDPOINT}</pre><h2>Claude Code</h2><pre dir="ltr">claude mcp add --transport http --client-id s3geo-mcp s3geo {ENDPOINT}</pre><p>سپس داخل Claude Code دستور <code dir="ltr">/mcp</code> را اجرا و ورود مرورگری را تکمیل کنید. شناسهٔ کلاینت از پیش ثبت‌شده s3geo-mcp است؛ ثبت آزاد کلاینت فعال نیست. اتصال واقعی روی دامنهٔ تولید باید پیش از انتشار نهایی آزمایش شود.</p><h2>کلاینت‌های دیگر</h2><p>در بخش افزودن MCP راه دور، Streamable HTTP و آدرس بالا را انتخاب کنید. پشتیبانی OAuth و تنظیم header به کلاینت بستگی دارد. برای کلاینت دارای header می‌توانید کلید شخصی محدود بسازید و در Authorization به صورت Bearer قرار دهید.</p><h2>ابزارها</h2><dl>{['list_projects','list_datasets','describe_dataset','preview_analysis','run_analysis','get_analysis_status','get_analysis_results'].map(name=><div key={name}><dt dir="ltr">{name}</dt><dd>{name==='run_analysis'?'ثبت تحلیل پایدار با یک شناسهٔ یکتا':name==='preview_analysis'?'بررسی داده و ورودی بدون اجرای تحلیل':'دسترسی به اطلاعات مجاز حساب و تحلیل'}</dd></div>)}</dl><h2>محدودیت نسخهٔ فعلی</h2><p>ورودی فعلی یک لایهٔ GeoJSON، حداکثر ۱۰۰ مگابایت است. عملیات عرضه‌شده: مساحت و محیط، حریم، مرکز هندسی و اعتبارسنجی هندسه. اندازه‌گیری‌ها در UTM محلی انجام می‌شوند؛ دادهٔ گسترده در چند ناحیه به بررسی CRS نیاز دارد. نتیجهٔ نقشه در وب باز می‌شود؛ نمایش داخل همهٔ کلاینت‌ها تضمین نشده است.</p><a href="/account">مدیریت کلیدهای شخصی</a></article>;}
function Account({me}:{me:Me}){
 const [connections,setConnections]=useState(''),[keys,setKeys]=useState<Key[]>([]),[usage,setUsage]=useState(0),[name,setName]=useState(''),[secret,setSecret]=useState(''),[error,setError]=useState(''),[busy,setBusy]=useState(false);
 useEffect(()=>{request<{manage_url:string}>('/account/connections').then(r=>setConnections(r.manage_url)).catch(e=>setError(e.message));request<Key[]>('/account/tokens').then(setKeys).catch(e=>setError(e.message));request<{bytes:number}>('/account/usage').then(r=>setUsage(Number(r.bytes))).catch(e=>setError(e.message));},[]);
 async function create(e:React.FormEvent){e.preventDefault();setBusy(true);setError('');setSecret('');try{const r=await request<Key&{token:string}>('/account/tokens','POST',{name,scopes:SCOPES},me.csrf_token);setSecret(r.token);setKeys(await request<Key[]>('/account/tokens'));setName('');}catch(e){setError((e as Error).message);}finally{setBusy(false);}}
 async function revoke(id:string){try{await request('/account/tokens/'+id,'DELETE',undefined,me.csrf_token);setKeys(await request<Key[]>('/account/tokens'));setSecret('');}catch(e){setError((e as Error).message);}}
 return <><section className="public-panel"><h2>حساب شما</h2><p>شناسه: <code dir="ltr">{me.user_id}</code></p><p>فضای مصرف‌شده: {(usage/1024/1024).toFixed(1)} مگابایت از ۱۰۲۴ مگابایت</p><meter aria-label="مصرف فضا" min="0" max="1073741824" value={usage}/><p>اتصال OAuth نیازی به ساخت کلید دستی ندارد. لغو دسترسی از حساب هویت انجام می‌شود؛ access token صادرشده حداکثر پنج دقیقه اعتبار دارد.</p>{connections&&<a href={connections}>مدیریت اتصال‌های OAuth و امنیت حساب</a>}</section><section className="public-panel"><h2>کلیدهای شخصی</h2>{error&&<p role="alert">{error}</p>}<form onSubmit={create}><label htmlFor="key-name">نام کلید</label><input id="key-name" required maxLength={100} value={name} onChange={e=>setName(e.target.value)}/><p>اعتبار ۳۰ روز؛ دسترسی به پروژه‌ها، داده‌ها و اجرای تحلیل خودتان. کلید اجازهٔ مدیریت حساب ندارد.</p><button disabled={busy}>ساخت کلید شخصی</button></form>{secret&&<div role="status" className="secret-panel"><p>این کلید فقط همین بار نمایش داده می‌شود. آن را در محل امن نگه دارید.</p><textarea dir="ltr" aria-label="کلید شخصی تازه" readOnly value={secret}/><button onClick={()=>setSecret('')}>پنهان کردن کلید</button></div>}{!keys.length?<p>هنوز کلیدی نساخته‌اید.</p>:<ul className="plain-list">{keys.map(key=><li key={key.id}><span>{key.name} · {key.revoked_at?'لغوشده':'تا '+new Date(key.expires_at).toLocaleDateString('fa-IR')}</span>{!key.revoked_at&&<button onClick={()=>revoke(key.id)}>لغو {key.name}</button>}</li>)}</ul>}</section></>;
}
function Workspace({me}:{me:Me}){
 const [projects,setProjects]=useState<Resource[]>([]),[project,setProject]=useState(''),[datasets,setDatasets]=useState<Resource[]>([]),[dataset,setDataset]=useState(''),[name,setName]=useState(''),[query,setQuery]=useState(''),[operation,setOperation]=useState('area_perimeter'),[distance,setDistance]=useState(500),[job,setJob]=useState<Job|null>(null),[error,setError]=useState(''),[busy,setBusy]=useState(false);
 useEffect(()=>{request<Resource[]>('/projects').then(setProjects).catch(e=>setError(e.message));},[]);
 useEffect(()=>{if(project)request<Resource[]>('/projects/'+project+'/data-sources').then(setDatasets).catch(e=>setError(e.message));},[project]);
 useEffect(()=>{if(!job||!['queued','running'].includes(job.status))return;const timer=setInterval(()=>{request<Job>('/analysis-jobs/'+job.id).then(setJob).catch(e=>setError(e.message));},2000);return()=>clearInterval(timer);},[job]);
 async function create(e:React.FormEvent){e.preventDefault();try{const r=await request<Resource>('/projects','POST',{name},me.csrf_token);setProjects(await request<Resource[]>('/projects'));setProject(r.id);setDataset('');setName('');}catch(e){setError((e as Error).message);}}
 async function upload(file:File|undefined){if(!file)return;setBusy(true);setError('');try{const form=new FormData();form.append('project_id',project);form.append('file',file);const r=await request<Resource>('/uploads/vector','POST',form,me.csrf_token);setDatasets(await request<Resource[]>('/projects/'+project+'/data-sources'));setDataset(r.id);}catch(e){setError((e as Error).message);}finally{setBusy(false);}}
 async function analyze(e:React.FormEvent){e.preventDefault();setBusy(true);setError('');try{setJob(await request<Job>('/analysis-jobs','POST',{project_id:project,dataset_ids:[dataset],query,operation,distance_m:operation==='buffer'?distance:null,idempotency_key:crypto.randomUUID()},me.csrf_token));}catch(e){setError((e as Error).message);}finally{setBusy(false);}}
 return <div className="workspace-grid"><section className="public-panel"><h2>پروژه و داده</h2><form onSubmit={create}><label htmlFor="project-name">نام پروژهٔ جدید</label><input id="project-name" required value={name} onChange={e=>setName(e.target.value)}/><button>ساخت پروژه</button></form><label htmlFor="project">پروژه</label><select id="project" value={project} onChange={e=>{setProject(e.target.value);setDataset('');setDatasets([]);}}><option value="">پروژه را انتخاب کنید</option>{projects.map(p=><option key={p.id} value={p.id}>{p.data.name}</option>)}</select><label htmlFor="upload">بارگذاری GeoJSON با مختصات WGS84</label><input id="upload" type="file" accept=".geojson,.json" disabled={!project||busy} onChange={e=>upload(e.target.files?.[0])}/><p>حداکثر ۱۰۰ مگابایت؛ فایل شما برای سایر کاربران قابل مشاهده نیست.</p></section><section className="public-panel"><h2>تحلیل</h2>{error&&<p role="alert">{error}</p>}<form onSubmit={analyze}><label htmlFor="dataset">لایهٔ ورودی</label><select id="dataset" value={dataset} required onChange={e=>setDataset(e.target.value)}><option value="">لایه را انتخاب کنید</option>{datasets.map(d=><option key={d.id} value={d.id}>{d.data.name}</option>)}</select><label htmlFor="operation">عملیات</label><select id="operation" value={operation} onChange={e=>setOperation(e.target.value)}><option value="area_perimeter">مساحت و محیط</option><option value="buffer">حریم</option><option value="centroid">مرکز هندسی</option><option value="validate_geometry">اعتبارسنجی هندسه</option></select>{operation==='buffer'&&<><label htmlFor="distance">فاصلهٔ حریم به متر</label><input id="distance" type="number" min="1" max="100000" value={distance} onChange={e=>setDistance(Number(e.target.value))}/></>}<label htmlFor="query">توضیح درخواست</label><textarea id="query" required value={query} onChange={e=>setQuery(e.target.value)} placeholder="مثلاً مساحت هر قطعه را محاسبه کن"/><button disabled={busy||!dataset}>{busy?'در حال ثبت…':'اجرای تحلیل'}</button></form>{job&&<div role="status"><p>وضعیت: {{queued:'در صف',running:'در حال اجرا',succeeded:'تکمیل‌شده',failed:'ناموفق',cancelled:'لغوشده'}[job.status]||job.status}</p>{job.status==='succeeded'&&<a href={'/results/'+job.id}>مشاهدهٔ نتیجه و نقشه</a>}{job.status==='failed'&&<p>تحلیل کامل نشد؛ ورودی و عملیات را بررسی کنید.</p>}</div>}</section></div>;
}
function Result({jobId}:{jobId:string}){
 const [result,setResult]=useState<{summary:string;artifacts:{download_url:string;name:string}[]}|null>(null),[error,setError]=useState('');
 useEffect(()=>{request<{summary:string;artifacts:{download_url:string;name:string}[]}>('/analysis-jobs/'+encodeURIComponent(jobId)+'/results').then(setResult).catch(e=>setError(e.message));},[jobId]);
 return <section className="public-panel">{error?<p role="alert">{error}</p>:!result?<p role="status">در حال بارگیری…</p>:<><p>{result.summary}</p>{result.artifacts.map(a=><p key={a.name}><a href={a.download_url}>دریافت {a.name}</a></p>)}<ResultMap jobId={jobId}/></>}</section>;
}
import {useRef} from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
function ResultMap({jobId}:{jobId:string}){
 const ref=useRef<HTMLDivElement>(null);
 const [error,setError]=useState('');
 useEffect(()=>{let map:L.Map|undefined;let active=true;request<{geojson:GeoJSON.FeatureCollection}>('/analysis-jobs/'+encodeURIComponent(jobId)+'/files/result.json').then(result=>{if(!active||!ref.current)return;map=L.map(ref.current);const layer=L.geoJSON(result.geojson).addTo(map);const bounds=layer.getBounds();if(bounds.isValid())map.fitBounds(bounds.pad(.1));else map.setView([0,0],2);}).catch(e=>setError(e.message));return()=>{active=false;map?.remove();};},[jobId]);
 return <><p>نمای هندسهٔ خروجی؛ برای حفظ حریم خصوصی، نقشهٔ پایهٔ خارجی بارگیری نمی‌شود.</p><div ref={ref} className="result-map" role="region" aria-label="نقشهٔ نتیجه"/>{error&&<p role="alert">{error}</p>}</>;
}
