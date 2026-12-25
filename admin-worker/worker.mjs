// Free News Club administrator console. Secrets are configured only in Worker bindings.
const ORIGIN='https://free-news-club-admin.my-name-is-li-xiao.workers.dev';
const SITE='https://jokerli289.github.io/free-news-club/';
const REPO='JokerLi289/free-news-club', REPO_ID=1451667112, OWNER_ID=192761063;
const GH='https://api.github.com', WORKFLOW='/repos/'+REPO+'/actions/workflows/update.yml';
const SC='__Host-fnc_session', OC='__Host-fnc_oauth', te=new TextEncoder(), td=new TextDecoder();
const baseHeaders={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','X-Frame-Options':'DENY','Content-Security-Policy':"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'","Permissions-Policy":"camera=(), microphone=(), geolocation=()"};
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const now=()=>Math.floor(Date.now()/1000);
const b64=b=>btoa(String.fromCharCode(...new Uint8Array(b))).replace(/=/g,'').replace(/\+/g,'-').replace(/\//g,'_');
const un64=s=>Uint8Array.from(atob(s.replace(/-/g,'+').replace(/_/g,'/')),c=>c.charCodeAt(0));
const random=()=>b64(crypto.getRandomValues(new Uint8Array(32)));
const css=':root{color-scheme:light;font:16px/1.55 system-ui,-apple-system,sans-serif;color:#193834;background:#f0f3ed}*{box-sizing:border-box}body{margin:0}main{max-width:1050px;margin:auto;padding:20px}header{background:#0c3431;color:white;padding:24px 28px;border-radius:18px;display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}header small{color:#bae2ce}h1,h2,p{margin:0 0 12px}h1{font-size:clamp(25px,5vw,38px)}h2{font-size:22px}section{background:white;border:1px solid #d4dfd7;border-radius:14px;padding:20px;margin:16px 0}a{color:#17674f}header a{color:#cdebdc}.muted{color:#536c65}.kpi{display:grid;grid-template-columns:repeat(auto-fit,minmax(128px,1fr));gap:12px}.kpi div{background:#e9f2ec;padding:12px;border-radius:9px}.num{display:block;font-size:27px;font-weight:800}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:7px}.pill{background:#edf2ee;padding:9px;border-radius:8px;font-size:14px;overflow-wrap:anywhere}.good{color:#146248}.warn{color:#96561f}.bad{color:#a93232}button,.btn{color:white;text-decoration:none;background:#17674f;border:0;border-radius:8px;padding:10px 16px;font:inherit;cursor:pointer;display:inline-block}button:disabled{background:#9aaba4;cursor:default}button:focus-visible,a:focus-visible{outline:3px solid #dd8c17;outline-offset:4px}.row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.table-wrap{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:14px;text-align:left}td,th{border-bottom:1px solid #e6e8e4;padding:9px;vertical-align:top}td>a{overflow-wrap:anywhere}.article{padding:8px 0;border-bottom:1px solid #e9efea;overflow-wrap:anywhere}.tag{display:inline-block;font-size:12px;color:#536c65;margin-left:6px}.login{max-width:560px;margin:9vh auto}.alert{border-left:4px solid #b57924;padding:12px;background:#fff5dd;margin:12px 0}.sub{font-size:13px}@media(max-width:520px){main{padding:10px}header,section{padding:16px}.grid{grid-template-columns:1fr 1fr}.sub{font-size:12px}}';
function page(title,body,status=200,headers={}){
 return new Response('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+esc(title)+'</title><style>'+css+'</style><main>'+body+'</main></html>',{status,headers:{...baseHeaders,'Content-Type':'text/html; charset=utf-8',...headers}});
}
function redirect(url,cookies=[]){const h=new Headers({...baseHeaders,Location:url});for(const c of cookies)h.append('Set-Cookie',c);return new Response(null,{status:303,headers:h})}
function cookie(name,value,max){return name+'='+value+'; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age='+max}
function getCookie(req,name){const found=(req.headers.get('cookie')||'').split(';').map(x=>x.trim()).filter(x=>x.startsWith(name+'='));return found.length===1?found[0].slice(name.length+1):''}
async function key(env){return crypto.subtle.importKey('raw',await crypto.subtle.digest('SHA-256',te.encode('fnc-admin:session:v1:'+env.GITHUB_CLIENT_SECRET)),{name:'AES-GCM'},false,['encrypt','decrypt'])}
async function seal(obj,env,purpose){const iv=crypto.getRandomValues(new Uint8Array(12));const ciphertext=await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:te.encode(purpose)},await key(env),te.encode(JSON.stringify(obj)));return b64(iv)+'.'+b64(ciphertext)}
async function open(value,env,purpose){try{if(value.length>3800)return null;const p=value.split('.');if(p.length!==2)return null;const plain=await crypto.subtle.decrypt({name:'AES-GCM',iv:un64(p[0]),additionalData:te.encode(purpose)},await key(env),un64(p[1]));const data=JSON.parse(td.decode(plain));return Number.isInteger(data.exp)&&data.exp>now()?data:null}catch{return null}}
function link(url){try{const u=new URL(url);return ['http:','https:'].includes(u.protocol)&&!u.username&&!u.password?esc(u.href):'#'}catch{return '#'}}
function time(v){try{return new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false}).format(new Date(v))}catch{return '—'}}
function stateLabel(s){return ({ok:'正常',cached:'沿用缓存',error:'异常',success:'成功',failure:'失败',cancelled:'取消',in_progress:'运行中',queued:'排队中',waiting:'等待中',pending:'等待中',requested:'已请求',completed:'完成',skipped:'跳过',neutral:'中性'})[s]||'未知'}
function stateClass(s){return ['ok','success'].includes(s)?'good':['failure','error'].includes(s)?'bad':'warn'}
async function github(path,token,init={}){
 const r=await fetch(GH+path,{...init,redirect:'error',headers:{'User-Agent':'Free-News-Club-Admin','Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28',Authorization:'Bearer '+token,...init.headers}});
 if(!r.ok)throw new Error('GitHub API '+r.status);
 return r.status===204?null:await r.json();
}
async function verify(token){
 const [u,r]=await Promise.all([github('/user',token),github('/repos/'+REPO,token)]);
 return u.id===OWNER_ID&&String(u.login).toLowerCase()==='jokerli289'&&r.id===REPO_ID&&r.permissions?.push===true;
}
function login(error=''){return page('Free News Club 管理员登录','<section class="login"><header><div><small>FREE NEWS CLUB / ADMIN</small><h1>管理员登录</h1></div></header><section><h2>欢迎回来</h2><p class="muted">仅限站点所有者。首次通过 GitHub 授权后，在这里查看和操作，不需要进入 GitHub 仓库页面。</p>'+ (error?'<p class="alert">'+esc(error)+'</p>':'')+'<a class="btn" href="/login">安全登录</a><p class="sub muted" style="margin-top:12px">登录有效期最长 7 小时；退出后需重新登录。</p></section><a href="'+SITE+'">返回新闻首页</a></section>')}
function form(csrf,action,label,disabled=false){return '<form method="post" action="'+action+'"><input type="hidden" name="csrf" value="'+esc(csrf)+'"><button'+(disabled?' disabled':'')+'>'+esc(label)+'</button></form>'}
function adminPage(s,d,runs,commits,jobs,notice){
 const statuses=Object.entries(d.source_status||{}), good=statuses.filter(([,x])=>x==='ok').length, items=Array.isArray(d.items)?d.items:[];
 const active=runs.some(r=>['queued','in_progress','waiting','pending','requested'].includes(r.status));
 const runRows=runs.map(r=>'<tr><td>#'+esc(r.run_number)+'</td><td>'+esc(time(r.created_at))+'</td><td class="'+stateClass(r.conclusion||r.status)+'">'+stateLabel(r.conclusion||r.status)+'</td><td>'+esc(r.event)+'</td></tr>').join('');
 const jobsRows=jobs.map(j=>'<div class="pill '+stateClass(j.conclusion||j.status)+'">'+esc(j.name)+' · '+stateLabel(j.conclusion||j.status)+'</div>').join('');
 const commitRows=commits.map(c=>'<tr><td><a href="https://github.com/'+REPO+'/commit/'+esc(c.sha)+'" target="_blank" rel="noopener">'+esc(c.sha.slice(0,7))+'</a></td><td>'+esc(time(c.commit?.committer?.date))+'</td><td>'+esc(String(c.commit?.message||'').split('\n')[0])+'</td></tr>').join('');
 const feedRows=statuses.map(([k,v])=>'<div class="pill '+stateClass(v)+'">'+esc(k)+' · '+stateLabel(v)+'</div>').join('');
 const articleRows=items.map(i=>'<div class="article"><a href="'+link(i.link)+'" target="_blank" rel="noopener">'+esc(i.title)+'</a><span class="tag">'+esc(i.group)+' | '+esc(i.source)+(i.cached?' | 缓存':'')+'</span></div>').join('');
 return page('Free News Club 管理后台','<header><div><small>FREE NEWS CLUB / CONTROL ROOM</small><h1>管理员控制台</h1><span>站点所有者已验证</span></div><div class="row"><a href="'+SITE+'">新闻首页 ↗</a>'+form(s.csrf,'/logout','退出登录')+'</div></header>'+
 '<section><h2>运行概况</h2><p class="muted">最近一次已发布快照：'+esc(d.generated_at||'—')+'（北京时间）</p><div class="kpi"><div>入选新闻<span class="num">'+items.length+'</span></div><div>候选新闻<span class="num">'+esc(d.raw_total??'—')+'</span></div><div>健康信源<span class="num">'+good+'/'+statuses.length+'</span></div><div>采集任务<span class="num">'+(active?'进行中':'空闲')+'</span></div></div></section>'+
 '<section><h2>手动更新</h2><p class="muted">触发原有每小时采集工作流，不会更改自动更新计划。</p>'+(notice?'<p class="alert">'+esc(notice)+'</p>':'')+'<div class="row">'+form(s.csrf,'/refresh','立即触发更新',active)+'<a href="/">刷新运行状态</a></div>'+(active?'<p class="sub muted">已有更新任务，等待其完成后再触发。</p>':'')+'</section>'+
 '<section><h2>信源状态</h2><p class="muted">当前一期抓取结果；本版不提供删除和编辑 RSS，以免影响发布。</p><div class="grid">'+(feedRows||'<p>暂无数据</p>')+'</div></section>'+
 '<section><h2>最近采集记录</h2><div class="table-wrap"><table><thead><tr><th>运行</th><th>北京时间</th><th>状态</th><th>触发方式</th></tr></thead><tbody>'+runRows+'</tbody></table></div>'+(jobsRows?'<h3>最新任务步骤</h3><div class="grid">'+jobsRows+'</div>':'')+'</section>'+
 '<section><h2>发布与提交记录</h2><div class="table-wrap"><table><thead><tr><th>版本</th><th>北京时间</th><th>内容</th></tr></thead><tbody>'+commitRows+'</tbody></table></div></section>'+
 '<section><h2>本期新闻查看</h2><p class="muted">仅查看本期入选内容；不直接编辑已发布新闻。</p><details><summary>展开 '+items.length+' 篇新闻</summary>'+articleRows+'</details></section>');
}
async function dispatch(s,env){
 if(!await verify(s.token))return false;
 const runs=(await github(WORKFLOW+'/runs?per_page=10',s.token)).workflow_runs||[];
 if(runs.some(r=>['queued','in_progress','waiting','pending','requested'].includes(r.status)))return 'busy';
 await github(WORKFLOW+'/dispatches',s.token,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ref:'main'})});return true
}
async function handle(req,env){
 const url=new URL(req.url);if(url.origin!==ORIGIN)return page('无效地址','<h1>请通过正式管理员地址访问。</h1>',404);
 if(!env.GITHUB_CLIENT_ID||!env.GITHUB_CLIENT_SECRET||env.GITHUB_CLIENT_SECRET.length<20)return page('配置中','<section class="login"><h1>管理员后台配置中</h1><p>暂未启用登录及管理操作。</p><a href="'+SITE+'">返回首页</a></section>',503);
 const path=url.pathname;
 if(req.method==='GET'&&path==='/login'){
 const flow={state:random(),verifier:random(),exp:now()+600};
 const challenge=b64(await crypto.subtle.digest('SHA-256',te.encode(flow.verifier)));
 const p=new URLSearchParams({client_id:env.GITHUB_CLIENT_ID,redirect_uri:ORIGIN+'/callback',state:flow.state,code_challenge:challenge,code_challenge_method:'S256',login:'JokerLi289'});
 return redirect('https://github.com/login/oauth/authorize?'+p,[cookie(OC,await seal(flow,env,'oauth'),600)]);
 }
 if(req.method==='GET'&&path==='/callback'){
 const flow=await open(getCookie(req,OC),env,'oauth');
 if(!flow||url.searchParams.get('state')!==flow.state||!url.searchParams.get('code'))return redirect('/?error=login',[cookie(OC,'',0)]);
 try{
 const tokenRes=await fetch('https://github.com/login/oauth/access_token',{method:'POST',redirect:'error',headers:{'Content-Type':'application/x-www-form-urlencoded','Accept':'application/json'},body:new URLSearchParams({client_id:env.GITHUB_CLIENT_ID,client_secret:env.GITHUB_CLIENT_SECRET,code:url.searchParams.get('code'),redirect_uri:ORIGIN+'/callback',code_verifier:flow.verifier,repository_id:String(REPO_ID)})});
 if(!tokenRes.ok)throw new Error('exchange');
 const t=await tokenRes.json();if(typeof t.access_token!=='string'||!await verify(t.access_token))throw new Error('permission');
 const ttl=Math.min(7*3600,Number(t.expires_in)||7*3600);
 if(ttl<1)throw new Error('expiry');
 const sess={token:t.access_token,exp:now()+ttl,csrf:random()};
 return redirect('/',[cookie(OC,'',0),cookie(SC,await seal(sess,env,'session'),ttl)]);
 }catch{return redirect('/?error=login',[cookie(OC,'',0),cookie(SC,'',0)])}
 }
 const s=await open(getCookie(req,SC),env,'session');
 if(!s||typeof s.token!=='string'||typeof s.csrf!=='string'){
 if(req.method==='GET'&&path==='/')return login(url.searchParams.has('error')?'登录未成功，请确认站点所有者账号与应用安装权限。':'');
 return page('未授权','<h1>请先登录</h1><a href="/">登录页面</a>',401);
 }
 if(req.method==='POST'&&['/refresh','/logout'].includes(path)){
 if(req.headers.get('origin')!==ORIGIN||!req.headers.get('content-type')?.startsWith('application/x-www-form-urlencoded'))return page('禁止操作','<h1>请求来源无效</h1>',403);
 if(Number(req.headers.get('content-length')||0)>2048)return page('禁止操作','<h1>请求太大</h1>',413);
 const formData=await req.formData();if(formData.get('csrf')!==s.csrf)return page('禁止操作','<h1>请求校验失败</h1>',403);
 if(path==='/logout')return redirect('/',[cookie(SC,'',0),cookie(OC,'',0)]);
 try{const result=await dispatch(s,env);return redirect(result===true?'/?notice=sent':result==='busy'?'/?notice=busy':'/?error=login')}catch{return redirect('/?notice=failed')}
 }
 if(req.method!=='GET'||path!=='/')return page('未找到','<h1>未找到页面</h1>',404);
 try{
 if(!await verify(s.token))return redirect('/?error=login',[cookie(SC,'',0)]);
 const [d,runData,commits]=await Promise.all([
 github('/repos/'+REPO+'/contents/data/latest.json',s.token,{headers:{Accept:'application/vnd.github.raw+json'}}),
 github(WORKFLOW+'/runs?per_page=10',s.token),
 github('/repos/'+REPO+'/commits?sha=main&per_page=8',s.token)
 ]);
 const runs=runData.workflow_runs||[];
 let jobs=[];if(runs[0]&&Number.isInteger(runs[0].id)){try{jobs=(await github('/repos/'+REPO+'/actions/runs/'+runs[0].id+'/jobs?per_page=20',s.token)).jobs||[]}catch{}}
 const notice=({sent:'更新请求已被 GitHub 接收。请刷新状态确认实际运行结果。',busy:'已有采集任务，未重复触发。',failed:'未能触发更新，可能是权限不足或服务暂时不可用。'})[url.searchParams.get('notice')]||'';
 return adminPage(s,d,runs,commits,jobs,notice);
 }catch{return page('暂时不可用','<section class="login"><h1>暂时无法读取运行状态</h1><p>请重新登录或稍后重试。没有修改网站数据。</p><div class="row"><a href="/">重试</a>'+form(s.csrf,'/logout','退出登录')+'</div></section>',503)}
}
export default {async fetch(req,env){try{return await handle(req,env)}catch{return page('服务异常','<h1>服务暂时不可用，请稍后重试。</h1>',503)}}};
