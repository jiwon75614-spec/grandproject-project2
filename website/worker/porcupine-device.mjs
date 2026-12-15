// Device credentials authorize only the porcupine live-state upload route.
export async function deviceUploadAuthorized(request,env){
 const header=request.headers.get('authorization')||'';
 if(!env.PORCUPINE_DEVICE_TOKEN_HASH||!header.startsWith('Bearer '))return false;
 const token=header.slice(7);if(token.length<32||token.length>256)return false;
 const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(token));
 const hex=Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,'0')).join('');
 return hex===env.PORCUPINE_DEVICE_TOKEN_HASH;
}
