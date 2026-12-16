import type {Change,Run,Details} from './types'
export class ApiError extends Error { constructor(public code:string,message:string,public status:number){super(message)} }
let csrfToken=''
export function setCsrf(value:string){csrfToken=value}
export async function api<T>(path:string,init?:RequestInit):Promise<T>{
 const response=await fetch('/api'+path,{...init,headers:{'Content-Type':'application/json',...(csrfToken&&init?.method&&init.method!=='GET'?{'X-CSRF-Token':csrfToken}:{}),...(init?.headers||{})}})
 if(response.status===401&&!path.startsWith('/auth/'))window.dispatchEvent(new Event('logicguard:session-ended'))
 if(!response.ok){let body:{code?:string;message?:string;detail?:unknown}={};try{body=await response.json()}catch{ /* invalid upstream response */ }throw new ApiError(body.code||'HTTP_ERROR',body.message||(typeof body.detail==='string'?body.detail:undefined)||`Request failed (${response.status})`,response.status)}
 return response.json() as Promise<T>
}
export const post=<T>(path:string,data:unknown={})=>api<T>(path,{method:'POST',body:JSON.stringify(data)})
export const getChange=(id:string)=>api<Change>('/changes/'+encodeURIComponent(id))
export const getRun=(id:string)=>api<Run>('/runs/'+encodeURIComponent(id))
export const getDetails=(id:string)=>api<Details>('/runs/'+encodeURIComponent(id)+'/details')
