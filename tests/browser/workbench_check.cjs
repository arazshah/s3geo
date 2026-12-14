const {chromium}=require('@playwright/test');
const fs=require('fs');
(async()=>{let browser=await chromium.launch();try{
for(const viewport of [{width:1280,height:900},{width:375,height:812}]){
const context=await browser.newContext({ignoreHTTPSErrors:true,viewport});
const session=JSON.parse(fs.readFileSync('/tmp/s3geo-adapter-browser/session.json'));
await context.addCookies([{name:'__Host-s3geo',value:session.cookie,url:'https://localhost:8449',secure:true,httpOnly:true,sameSite:'Lax'}]);
const page=await context.newPage();await page.goto('https://localhost:8449/live');
for(const title of ['Projects','Data Sources','History','Plugins','Settings'])await page.getByTitle(title,{exact:true}).waitFor();
const result=await page.evaluate(async()=>{
const base='/api/spatial';const csrf=(await(await fetch('/api/v1/auth/me')).json()).csrf_token;
const headers={'Content-Type':'application/json','X-CSRF-Token':csrf};
let response=await fetch(base+'/projects',{method:'POST',headers,body:JSON.stringify({name:'Browser map'})});if(!response.ok)throw Error('project '+response.status);const project=await response.json();
let form=new FormData();form.append('project_id',project.project_id);form.append('file',new Blob([JSON.stringify({type:'FeatureCollection',features:[]})],{type:'application/geo+json'}),'browser.geojson');
response=await fetch(base+'/uploads/vector',{method:'POST',headers:{'X-CSRF-Token':csrf},body:form});if(!response.ok)throw Error('upload '+response.status);const upload=await response.json();
response=await fetch(base+'/data-sources/'+upload.upload_id+'/preview');if(!response.ok)throw Error('preview '+response.status);
response=await fetch(base+'/uploads/'+upload.upload_id+'/file');const bytes=await response.arrayBuffer();if(!response.ok||!bytes.byteLength)throw Error('download');
response=await fetch(base+'/weights/save',{method:'POST',headers});if(response.status!==403)throw Error('global permission');
response=await fetch(base+'/projects',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':'wrong'},body:JSON.stringify({name:'Denied'})});if(response.status!==403)throw Error('CSRF');
return {project:project.project_id,upload:upload.upload_id,downloadBytes:bytes.byteLength};});
await page.getByTitle('Projects',{exact:true}).click();await page.screenshot({path:'/tmp/s3geo-adapter-browser/'+viewport.width+'.png'});
await context.clearCookies();await page.bringToFront();await page.evaluate(()=>window.dispatchEvent(new Event('focus')));
await page.getByText('Sign in to continue. Your work stays open in this tab.',{exact:false}).waitFor();
console.log('PASS',viewport.width,JSON.stringify(result));await context.close();
}
}finally{await browser.close();}})().catch(e=>{console.error(e);process.exit(1)});
