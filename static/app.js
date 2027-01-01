const STEPS=[
['roof','Roof overview','text','Poori chhat ki photo lijiye aur koi rukawat ho to batayiye.','Photograph the whole roof and mention any obstruction.','Describe the roof and visible obstructions.'],
['panels','Panel count','panels','Saare panels ki photo lijiye aur ginti boliye.','Photograph all panels and say the count.','Count the solar panels visible.'],
['mount','Mounting structure','text','Mounting structure ki paas se photo lijiye.','Take a close photo of the mounting structure.','Describe the mounting structure visible.'],
['inverter','Inverter serial','serial','Inverter serial number ki photo lijiye aur number boliye.','Photograph the inverter serial and say it.','Read the inverter serial number.'],
['meter','Meter reading','number','Meter ki photo lijiye aur reading boliye.','Photograph the meter and say the reading.','Read the meter reading as a number.'],
['cable','DC cable routing','text','DC cable routing ki photo lijiye.','Photograph the DC cable routing.','Describe the visible cable routing.'],
['earth','Earthing','text','Earthing connection ki paas se photo lijiye.','Take a close photo of the earthing connection.','Say whether an earthing connection is visible.']];
let db={jobs:[],lang:'hi',role:''},view='dash',openId=null,cur={},me=null;
async function api(path,body){const o=body===undefined?{}:{method:'POST',body:body instanceof FormData?body:JSON.stringify(body),headers:body instanceof FormData?{}:{'Content-Type':'application/json'}};
const r=await fetch('/api/'+path,o),d=await r.json().catch(()=>null);if(!r.ok){if(r.status===401&&path!=='login'){me=null;loginView()}throw new Error(d&&typeof d.detail==='string'?d.detail:'Request failed. Check the values and try again.')}return d}
const refresh=async()=>{db.jobs=await api('jobs');render()};
async function start(){try{me=await api('me')}catch(e){return loginView()}db.role=me.role;document.querySelector('.app').classList.remove('signin');await refresh()}
function loginView(){document.querySelector('.app').classList.add('signin');
const n=h('input',{autocomplete:'username',required:'',placeholder:'e.g. tech'}),p=h('input',{type:'password',autocomplete:'current-password',required:''}),msg=h('div',{role:'alert'});
const submit=async e=>{e.preventDefault();try{await api('login',{name:n.value.trim(),password:p.value});view='dash';await start()}catch(x){msg.replaceChildren(P(x.message,'bad'))}};
document.getElementById('main').replaceChildren(h('section',{class:'hero'},h('b',{},'SiteCheck Saathi'),h('h2',{},'Finish the evidence before you leave the roof.'),h('ul',{},h('li',{},'Guided photo checklist in Hindi or English'),h('li',{},'Mismatches flagged on site'),h('li',{},'Reports ready for supervisor review'))),
h('form',{class:'form',onsubmit:submit},h('h1',{},'Welcome back'),P('Sign in to continue your inspections.','mute'),h('label',{},'Name',n),h('label',{},'Password',p),h('button',{class:'go',type:'submit'},'Sign in'),msg))}
function h(tag,props,...kids){const e=document.createElement(tag);for(const k in props||{}){if(k.startsWith('on'))e[k]=props[k];else e.setAttribute(k,props[k])}e.append(...kids.flat().filter(x=>x!=null&&x!==false));return e}
const B=(t,fn,c)=>h('button',{onclick:fn,class:c||''},t);
const card=(...k)=>h('div',{class:'card'},...k);
const P=(t,c)=>h('p',{class:c||''},String(t));
function go(v,id){view=v;openId=id||null;cur={};refresh().catch(e=>alert(e.message))}
const items=j=>Object.values(j.items);
const flagged=j=>[...items(j),...(j.documents||[])].filter(r=>r.flags.length&&r.review!=='approved');
function status(j){if(items(j).some(r=>r.review==='retake'))return'Rework';if(items(j).length<STEPS.length)return'In progress';return flagged(j).length?'Needs review':'Ready'}
function render(){const tabs=[['dash','Dashboard'],['jobs','Jobs'],['new','New job'],['queue','Review queue'],['about','Settings and help']];
document.getElementById('nav').replaceChildren(h('b',{},'SiteCheck Saathi'),...tabs.map(([v,t])=>B(t,()=>go(v),view===v?'on':'')));
const m=document.getElementById('main');m.replaceChildren(...[{dash,jobs,new:newJob,queue,about,inspect,report}[view]()].flat());
}
function table(list){return list.length?list.map(j=>card(h('div',{class:'row between'},h('div',{},h('h2',{},j.site+' · '+j.customer),P(j.tech+' | '+status(j)+' | '+items(j).length+'/'+STEPS.length+' steps','mute')),h('div',{class:'row'},B(items(j).length<STEPS.length||status(j)==='Rework'?'Continue':'Open',()=>go('inspect',j.id),'go'),B('Report',()=>go('report',j.id)))))):[card(P('No jobs here yet.'),B('Create a job',()=>go('new'),'go'))]}
function dash(){const J=db.jobs,all=J.flatMap(items),done=J.filter(j=>items(j).length===STEPS.length),counts={};
all.forEach(r=>r.flags.forEach(f=>{const k=f.split(':')[0];counts[k]=(counts[k]||0)+1}));const max=Math.max(1,...Object.values(counts));
const ai=all.filter(r=>r.ms),avg=ai.length?(ai.reduce((a,r)=>a+r.ms,0)/ai.length/1000).toFixed(1)+' s':'No data';
const stat=(n,t)=>card(h('div',{class:'stat'},String(n)),P(t,'mute'));
return[h('h1',{},'Dashboard'),h('div',{class:'grid'},stat(J.length,'Jobs'),stat(done.length,'All steps recorded'),stat(J.filter(j=>flagged(j).length).length,'Jobs with open flags'),stat(avg,'Average AI check time')),
card(h('h2',{},'Flags by type'),Object.keys(counts).length?Object.entries(counts).map(([k,n])=>h('div',{},P(k+' ('+n+')'),h('div',{class:'bar',style:'width:'+n/max*100+'%'}))):P('Flags appear after inspections.','mute')),h('h2',{},'Recent jobs'),...table(J.slice(-3).reverse())]}
function jobs(){const q=h('input',{class:'full','aria-label':'Search jobs',placeholder:'Search site, customer or technician'}),out=h('div');
const draw=()=>out.replaceChildren(...table(db.jobs.filter(j=>(j.site+j.customer+j.tech).toLowerCase().includes(q.value.toLowerCase())).reverse()));q.oninput=draw;draw();return[h('h1',{},'Jobs'),q,h('p'),out]}
function newJob(){const f={},field=(k,t,v,type)=>h('label',{},t,f[k]=h('input',{value:v,type:type||'text'}));const msg=h('div');
return[h('h1',{},'New job'),card(field('site','Site ID','SITE-'+String(db.jobs.length+1).padStart(3,'0')),field('customer','Customer reference (no personal data)','Demo home'),field('serial','Expected inverter serial','INV48213'),field('panels','Expected panel count','10','number'),
B('Create and start inspection',async()=>{const b={};for(const k in f)b[k]=f[k].value.trim();b.panels=+b.panels;try{const r=await api('jobs',b);go('inspect',r.id)}catch(e){msg.replaceChildren(P(e.message,'bad'))}},'go full'),msg)]}
const job=()=>db.jobs.find(j=>j.id===openId);
function say(t){try{speechSynthesis.cancel();const u=new SpeechSynthesisUtterance(t);u.lang=db.lang+'-IN';speechSynthesis.speak(u)}catch(e){}}
function inspect(){const j=job(),s=STEPS.find(s=>j.items[s[0]]&&j.items[s[0]].review==='retake')||STEPS.find(s=>!j.items[s[0]]);
if(!s)return[h('h1',{},j.site),card(P('All steps are recorded.'),B('Open report',()=>go('report',j.id),'go'))];
const[k,title,type,hi,en]=s,prompt=db.lang==='hi'?hi:en,pv=h('div'),msg=h('div');
const ans=h('input',{class:'full','aria-label':'Your answer',placeholder:type==='text'?'Say what you observed':'Say or type the value'});ans.oninput=()=>msg.replaceChildren();
const file=h('input',{type:'file',accept:'image/*',capture:'environment','aria-label':'Photo',onchange:()=>file.files[0]&&photo(file.files[0],pv,msg)});
say(prompt);return[h('h1',{},j.site+' inspection'),h('div',{class:'cells'},STEPS.map(x=>h('i',{class:j.items[x[0]]&&j.items[x[0]].review!=='retake'?'on':''}))),
card(h('h2',{},title),P(prompt),j.items[k]?P('Supervisor asked for a retake.','bad'):null,file,pv,h('div',{class:'row'},B('🎤 Speak',()=>listen(ans,msg)),B('🔊 Repeat',()=>say(prompt))),ans,h('div',{class:'row'},B('Check this step',()=>check(j,s,ans.value.trim(),msg),'go'),B('Cannot capture',()=>{if(!ans.value.trim())return msg.replaceChildren(P('Type the reason in the answer box first.','bad'));send(j,k,ans.value.trim(),null,msg)}),B('Save and exit',()=>go('jobs'))),msg)]}
function listen(ans,msg){const R=window.SpeechRecognition||window.webkitSpeechRecognition,fail=()=>msg.replaceChildren(P('Microphone is not available here. Type your answer.','bad'));if(!R)return fail();
try{const r=new R();r.lang=db.lang+'-IN';r.onresult=e=>{const best=e.results[0][0];ans.value=best.transcript;cur.heard=ans.value.trim();cur.speech=best.confidence||null;msg.replaceChildren(P('Heard: '+ans.value+'. Correct it if needed.'))};r.onerror=fail;r.start();msg.replaceChildren(P('Listening…'))}catch(e){fail()}}
function quality(img){const w=400,ht=Math.max(3,Math.round(img.height*w/img.width)),c=h('canvas');c.width=w;c.height=ht;const x=c.getContext('2d');x.drawImage(img,0,0,w,ht);const d=x.getImageData(0,0,w,ht).data,g=[];let light=0;
for(let p=0;p<d.length;p+=4){const v=.3*d[p]+.59*d[p+1]+.11*d[p+2];g.push(v);light+=v}let a=0,b=0,n=0;
for(let y=1;y<ht-1;y++)for(let X=1;X<w-1;X++){const p=y*w+X,v=4*g[p]-g[p-1]-g[p+1]-g[p-w]-g[p+w];a+=v;b+=v*v;n++}
const f=[];if(b/n-(a/n)**2<60)f.push('Blurred photo: retake advised');if(light/g.length<50)f.push('Dark photo: retake advised');return f}
function photo(file,pv,msg){msg.replaceChildren();cur={...cur,file};const url=URL.createObjectURL(file);pv.replaceChildren(h('img',{src:url,alt:'Your photo'}))}
async function send(j,k,a,file,msg){const f=new FormData();if(cur.speech&&cur.heard===a)f.append('speech',cur.speech);f.append('answer',a);if(file)f.append('photo',file);msg.replaceChildren(P('Checking…'));
try{const r=await api('jobs/'+j.id+'/steps/'+k,f);msg.replaceChildren(P(r.seen?'AI sees: '+r.seen:'Saved.'),conf(r),...r.flags.map(t=>P('• '+t,'bad')),B('Continue',()=>go('inspect',j.id),'go'),B('Retake',()=>msg.replaceChildren(P('Choose a new photo, then check again.'))));say(r.flags[0]||(db.lang==='hi'?'Sab match ho gaya.':'All checks matched.'))}
catch(e){say(e.message);msg.replaceChildren(P(e.message,'bad'))}}
function check(j,[k],a,msg){if(!cur.file)return msg.replaceChildren(P('Add a photo first.','bad'));if(!a)return msg.replaceChildren(P('Speak or type your answer first.','bad'));send(j,k,a,cur.file,msg)}
const conf=r=>P('Photo reading confidence: '+(r.confidence||'not checked')+(r.speech!=null?' | Speech: '+Math.round(r.speech*100)+'%':' | Speech: not measured'),'mute');
function docCard(j,d){return card(h('h2',{},'Document: '+d.name),P('Read: '+(Object.entries(d.fields).map(([k,v])=>k+' = '+(v??'not found')).join(', ')||'nothing')),P('Reading confidence: '+d.confidence,'mute'),...d.flags.map(t=>P(t,'bad')),h('a',{href:d.url},'Download evidence'),d.review?P('Supervisor: '+d.review,'mute'):me.role==='Supervisor'&&d.flags.length?h('div',{class:'row'},B('Mark reviewed',async()=>{try{await api('jobs/'+j.id+'/documents/'+d.id+'/review',{});await refresh()}catch(e){alert(e.message)}},'go')):null)}
function docUpload(j){const msg=h('div'),f=h('input',{type:'file',accept:'application/pdf,image/*','aria-label':'Work order'});
return card(h('h2',{},'Add work order (PDF or photo)'),f,B('Upload and check',async()=>{if(!f.files[0])return msg.replaceChildren(P('Choose a file first.','bad'));const b=new FormData();b.append('file',f.files[0]);msg.replaceChildren(P('Checking…'));try{await api('jobs/'+j.id+'/documents',b);await refresh()}catch(e){msg.replaceChildren(P(e.message,'bad'))}},'go'),msg)}
function entry(j,s,actions){const r=j.items[s[0]];return card(h('h2',{},s[1]),r?[P('Reported: '+r.value+(r.read!=null?' | Photo reading: '+r.read:'')),conf(r),r.photo?h('img',{src:r.photo,alt:s[1]}):null,...(r.flags.length?r.flags.map(t=>P(t,'bad')):[P('Matched','ok')]),r.review?P('Supervisor: '+r.review,'mute'):null,actions]:P('Not recorded','bad'))}
async function decide(j,k,d){try{await api('jobs/'+j.id+'/steps/'+k+'/review',{decision:d});await refresh()}catch(e){alert(e.message)}}
function queue(){const sup=db.role==='Supervisor';const list=db.jobs.flatMap(j=>STEPS.filter(s=>{const r=j.items[s[0]];return r&&r.flags.length&&!r.review}).map(s=>[h('h2',{},j.site),entry(j,s,sup?h('div',{class:'row'},B('Approve',()=>decide(j,s[0],'approved'),'go'),B('Ask for retake',()=>decide(j,s[0],'retake'))):P('Waiting for a supervisor.','mute'))]));
return[h('h1',{},'Review queue'),...db.jobs.flatMap(j=>(j.documents||[]).filter(d=>d.flags.length&&!d.review).map(d=>docCard(j,d))),...(list.length?list.flat():[card(P('Nothing is waiting for review.'))])]}
function exportFile(name,data){const a=h('a',{href:URL.createObjectURL(new Blob([data])),download:name});a.click();URL.revokeObjectURL(a.href)}
function report(){const j=job(),msg=h('div');const csv=()=>[['Step','Value','Photo reading','Flags','Review','Confidence'],...STEPS.map(s=>{const r=j.items[s[0]]||{flags:['Not recorded']};return[s[1],r.value,r.read,r.flags.join('; '),r.review,r.confidence]})].map(row=>row.map(c=>{let t=String(c??'');if(/^[=+\-@]/.test(t))t="'"+t;return'"'+t.replace(/"/g,'""')+'"'}).join(',')).join('\n');
return[h('h1',{},'Evidence report: '+j.site),card(P(j.customer+' | '+j.tech+' | '+status(j)),P('This is an evidence record, not a safety or engineering certificate.','mute'),h('div',{class:'row'},B('Export CSV',()=>exportFile(j.site+'.csv',csv()),'go'),B('Export full JSON',()=>exportFile(j.site+'.json',JSON.stringify(j,null,2)))),msg),docUpload(j),...(j.documents||[]).map(d=>docCard(j,d)),...STEPS.map(s=>entry(j,s)),card(h('h2',{},'Audit trail'),j.log.map(t=>P(t,'mute')))]}
function about(){const s=h('select',{onchange:()=>db.lang=s.value},h('option',{value:'hi'},'Hinglish / Hindi'),h('option',{value:'en'},'English'));s.value=db.lang;
return[h('h1',{},'Settings and help'),card(h('label',{},'Spoken language',s),P('Signed in as '+me.name+' ('+me.role+')'),B('Sign out',async()=>{await api('logout',{});me=null;db.jobs=[];loginView()})),...[account()].flat(),card(h('h2',{},'Privacy and limits'),P('Photos are stored on your server and sent to the AI provider for reading. Avoid faces and customer documents. The app cannot verify torque, hidden wiring or structural strength.'))]}
function account(){const field=(t,type)=>{const i=h('input',{type});return[i,h('label',{},t,i)]},msg=h('div');
const run=async(fn,ok)=>{try{await fn();msg.replaceChildren(P(ok,'ok'))}catch(e){msg.replaceChildren(P(e.message,'bad'))}};
const[a,al]=field('Current password','password'),[b,bl]=field('New password (12+ characters)','password');
const box=card(h('h2',{},'Change password'),al,bl,B('Change',()=>run(async()=>{await api('password',{current:a.value,new:b.value});me=null;loginView()},'')),msg);
if(me.role!=='Supervisor')return box;
const[n,nl]=field('New technician name','text'),[p,pl]=field('Temporary password (12+ characters)','password'),list=h('div');
const load=async()=>list.replaceChildren(...(await api('users')).map(u=>h('div',{class:'row between'},u.name+' ('+u.role+(u.active?'':', disabled')+')',u.role==='Technician'?B(u.active?'Disable':'Enable',()=>run(async()=>{await api('users/'+u.name+'/toggle',{});await load()},'Updated.')):null)));
run(load,'');return[box,card(h('h2',{},'Team'),list,nl,pl,B('Add technician',()=>run(async()=>{await api('users',{name:n.value,password:p.value});await load()},'Added.'),'go'))]}
start();