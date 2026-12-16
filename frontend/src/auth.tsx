import {useEffect,useRef,useState} from 'react'
import {api,post,setCsrf} from './api'
import {App} from './workspace'

type Session={principal_id:string;role:string;csrf_token:string;expires_at:number}

export function AuthShell(){
 const [session,setSession]=useState<Session|null>(null)
 const [checking,setChecking]=useState(true)
 const [token,setToken]=useState('')
 const [error,setError]=useState('')
 const [busy,setBusy]=useState(false)
 const signingIn=useRef(false)
 useEffect(()=>{const end=()=>{setCsrf('');setSession(null);setError('Your session ended. Sign in again to continue.')};window.addEventListener('logicguard:session-ended',end);return()=>window.removeEventListener('logicguard:session-ended',end)},[])
 useEffect(()=>{api<Session>('/auth/session').then(s=>{setCsrf(s.csrf_token);setSession(s)}).catch(()=>setSession(null)).finally(()=>setChecking(false))},[])
 async function login(){if(signingIn.current)return;signingIn.current=true;setBusy(true);setError('');try{const s=await post<Session>('/auth/login',{token});setCsrf(s.csrf_token);setSession(s);setToken('')}catch(e){setError(e instanceof Error&&'status' in e&&e.status===401?'The bootstrap token was not accepted. Check the token and try again.':'Sign-in could not complete. Check that the local server is running and try again.')}finally{signingIn.current=false;setBusy(false)}}
 async function logout(){try{await post('/auth/logout');setCsrf('');setSession(null)}catch{setError('Sign-out failed. Try again before leaving this workspace.')}}
 if(checking)return <div className="auth-screen"><div className="auth-card">Checking local session…</div></div>
 if(!session)return <div className="auth-screen"><form className="auth-card" onSubmit={e=>{e.preventDefault();void login()}}><div className="brand auth-brand"><span className="brand-mark">L<span>G</span></span><div><strong>LogicGuard</strong><small>Release assurance</small></div></div><span className="eyebrow">Local authenticated workspace</span><h1>Sign in</h1><p>Enter the bootstrap token configured on this server. This local identity is not externally verified.</p><label>Bootstrap token<input type="password" autoComplete="off" value={token} onChange={e=>setToken(e.target.value)} required/></label>{error&&<p role="alert" className="alert error">{error}</p>}<button className="primary" disabled={busy||!token}>{busy?'Signing in…':'Sign in'}</button></form></div>
 return <App principal={session.principal_id} onLogout={()=>void logout()} sessionNotice={error}/>
}
