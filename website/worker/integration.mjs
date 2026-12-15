const json=(body,status=200)=>Response.json(body,{status,headers:{'Cache-Control':'no-store, private','Vary':'Cookie'}});
export function integrationOwner(request,env){
 const email=request.headers.get('oai-authenticated-user-email');
 if(!email)return 'UNAUTHENTICATED';
 return env.INTEGRATION_OWNER_EMAIL&&email.toLowerCase()===env.INTEGRATION_OWNER_EMAIL.toLowerCase()?'OWNER':'FORBIDDEN';
}
export async function integrationAccess(request,env){
 const role=integrationOwner(request,env);
 if(role!=='OWNER')return json({error:role,sign_in_url:'/signin-with-chatgpt?return_to=%2Fconnect'},role==='UNAUTHENTICATED'?401:403);
 if(request.method==='GET')return json({authorized:true,configured:!!env.AI_WRITE_TOKEN,write_endpoint:'/api/visibility',poll_interval_ms:2000});
 const origin=request.headers.get('origin');
 if(request.method!=='POST'||request.headers.get('x-wander-admin')!=='1'||origin&&origin!==new URL(request.url).origin)return json({error:'FORBIDDEN'},403);
 if(!env.AI_WRITE_TOKEN)return json({error:'WRITE_TOKEN_NOT_CONFIGURED'},503);
 return json({token:env.AI_WRITE_TOKEN,site_access_token:env.SITE_SERVICE_ACCESS_TOKEN||null,site_url:new URL(request.url).origin});
}
