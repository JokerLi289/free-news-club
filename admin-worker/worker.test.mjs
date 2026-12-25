import test from 'node:test';
import assert from 'node:assert/strict';
import worker from './worker.mjs';
const origin='https://free-news-club-admin.my-name-is-li-xiao.workers.dev', env={GITHUB_CLIENT_ID:'fake',GITHUB_CLIENT_SECRET:'fixture-secret-not-real-use-only-in-tests'};
const req=(path,init={})=>new Request(origin+path,init);
function cookies(r){return r.headers.getSetCookie().map(c=>c.split(';')[0]).filter(c=>!c.endsWith('='));}
let dispatches=0, ownerId=192761063, wrongRepo=false, busy=false;
globalThis.fetch=async (u,init={})=>{
 const url=new URL(u);
 if(url.host==='github.com'&&url.pathname==='/login/oauth/access_token')return Response.json({access_token:'test-token-not-real',expires_in:28800});
 assert.equal(url.host,'api.github.com');
 assert.equal(init.headers.Authorization,'Bearer test-token-not-real');
 if(url.pathname==='/user')return Response.json({id:ownerId,login:'JokerLi289'});
 if(url.pathname==='/repos/JokerLi289/free-news-club')return Response.json({id:wrongRepo?99:1451667112,permissions:{push:true}});
 if(url.pathname.endsWith('/contents/data/latest.json'))return Response.json({generated_at:'2026-12-25 14:22',raw_total:280,source_status:{'A':'ok'},items:[{title:'<script>alert(1)</script>',link:'javascript:alert(1)',group:'AI与数据',source:'A'}]});
 if(url.pathname.endsWith('/update.yml/runs'))return Response.json({workflow_runs:[{id:42,run_number:19,status:busy?'in_progress':'completed',conclusion:busy?null:'success',created_at:'2026-12-25T06:22:00Z',event:'schedule'}]});
 if(url.pathname.endsWith('/runs/42/jobs'))return Response.json({jobs:[{name:'update',status:'completed',conclusion:'success'}]});
 if(url.pathname.endsWith('/commits'))return Response.json([{sha:'abcdef987654321',commit:{message:'fixture <script>',committer:{date:'2026-12-25T06:23:00Z'}}}]);
 if(url.pathname.endsWith('/dispatches')){dispatches++;assert.deepEqual(JSON.parse(init.body),{ref:'main'});return new Response(null,{status:204})}
 throw new Error('Unexpected endpoint '+url.href);
};
async function login(){
 const start=await worker.fetch(req('/login'),env);
 assert.equal(start.status,303);const target=new URL(start.headers.get('location'));
 assert.equal(target.hostname,'github.com');assert.equal(target.searchParams.get('code_challenge_method'),'S256');
 const cookie=cookies(start)[0];assert.ok(start.headers.get('set-cookie').includes('HttpOnly'));
 const callback=await worker.fetch(req('/callback?code=fake&state='+target.searchParams.get('state'),{headers:{cookie}}),env);
 return {start,callback,cookie:cookies(callback).find(c=>c.startsWith('__Host-fnc_session='))};
}
test('missing configuration fails closed',async()=>{assert.equal((await worker.fetch(req('/'),{})).status,503)});
test('no session: login only, no admin page and no dispatch', async()=>{
 const r=await worker.fetch(req('/'),env);assert.match(await r.text(),/管理员登录/);
 const post=await worker.fetch(req('/refresh',{method:'POST',body:'csrf=x'}),env);assert.equal(post.status,401);assert.equal(dispatches,0);
});
test('OAuth mismatched state rejects',async()=>{
 const start=await worker.fetch(req('/login'),env);
 const result=await worker.fetch(req('/callback?code=fake&state=wrong',{headers:{cookie:cookies(start)[0]}}),env);
 assert.equal(result.headers.get('location'),'/?error=login');assert.equal(cookies(result).length,0)
});
test('non-owner and wrong repository denied',async()=>{
 ownerId=2;assert.equal((await login()).cookie,undefined);ownerId=192761063;wrongRepo=true;assert.equal((await login()).cookie,undefined);wrongRepo=false
});
test('authenticated dashboard renders escaped content, tokens not exposed',async()=>{
 const {cookie}=await login();
 assert.ok(cookie);const r=await worker.fetch(req('/',{headers:{cookie}}),env);const html=await r.text();assert.equal(r.status,200);
 assert.match(html,/管理员控制台/);assert.match(html,/健康信源/);assert.match(html,/1\/1/);assert.match(html,/立即触发更新/);
 assert.doesNotMatch(html,/<script>/);assert.doesNotMatch(html,/javascript:/);assert.doesNotMatch(html,/test-token-not-real/);
 assert.match(r.headers.get('content-security-policy'),/frame-ancestors 'none'/);
 assert.equal(r.headers.get('cache-control'),'no-store');
});
test('CSRF checks and duplicate/dispatch paths',async()=>{
 const {cookie}=await login(), r=await worker.fetch(req('/',{headers:{cookie}}),env), html=await r.text();
 const csrf=html.match(/name="csrf" value="([^"]+)"/)[1];
 const post=(token,originHeader)=>worker.fetch(req('/refresh',{method:'POST',headers:{cookie,origin:originHeader,'content-type':'application/x-www-form-urlencoded'},body:'csrf='+token}),env);
 assert.equal((await post(csrf,'https://bad.test')).status,403);assert.equal((await post('wrong',origin)).status,403);assert.equal(dispatches,0);
 busy=true;assert.equal((await post(csrf,origin)).headers.get('location'),'/?notice=busy');assert.equal(dispatches,0);
 busy=false;assert.equal((await post(csrf,origin)).headers.get('location'),'/?notice=sent');assert.equal(dispatches,1);
});
test('invalid, tampered and cross-origin cookies fail',async()=>{
 const {cookie}=await login();const i=cookie.indexOf('=')+10;const replacement=cookie[i]==='a'?'b':'a';const bad=cookie.slice(0,i)+replacement+cookie.slice(i+1);
 assert.match(await (await worker.fetch(req('/',{headers:{cookie:bad}}),env)).text(),/管理员登录/);
 assert.equal((await worker.fetch(new Request('https://wrong.workers.dev/'),env)).status,404);
});
