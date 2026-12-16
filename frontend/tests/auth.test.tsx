import {afterEach,describe,expect,it,vi} from 'vitest'
import {fireEvent,render,screen,waitFor,cleanup} from '@testing-library/react'
import {AuthShell} from '../src/auth'
import {setCsrf} from '../src/api'

afterEach(()=>{cleanup();vi.unstubAllGlobals();setCsrf('')})

describe('authenticated workspace',()=>{
 it('requires login, sends CSRF on logout and returns to sign-in',async()=>{
  const calls:{path:string;headers:Record<string,string>}[]=[]
  vi.stubGlobal('fetch',vi.fn(async(path:string,init?:RequestInit)=>{
   calls.push({path,headers:(init?.headers||{}) as Record<string,string>})
   if(path==='/api/auth/session')return {ok:false,status:401,json:async()=>({code:'AUTH_REQUIRED'})}
   if(path==='/api/auth/login')return {ok:true,status:200,json:async()=>({principal_id:'local-operator',role:'operator',csrf_token:'test-csrf',expires_at:9999999999})}
   if(path==='/api/auth/logout')return {ok:true,status:200,json:async()=>({logged_out:true})}
   const data=path.endsWith('/changes')||path.endsWith('/runs')||path.endsWith('/scenarios')||path.endsWith('/candidates')?[]:
    path.endsWith('/status')?{demo_mode:false,live_provider_enabled:false,provider_configured:false,worker_mode:'local_process',signing_enabled:false,trusted_key_configured:false}:{}
   return {ok:true,status:200,json:async()=>data}
  }))
  render(<AuthShell/>)
  fireEvent.change(await screen.findByLabelText('Bootstrap token'),{target:{value:'local-test-token'}})
  fireEvent.click(screen.getByRole('button',{name:'Sign in'}))
  expect(await screen.findByRole('heading',{name:'Overview'})).toBeTruthy()
  fireEvent.click(screen.getByRole('button',{name:'Sign out'}))
  expect(await screen.findByRole('heading',{name:'Sign in'})).toBeTruthy()
  await waitFor(()=>expect(calls.find(x=>x.path==='/api/auth/logout')?.headers['X-CSRF-Token']).toBe('test-csrf'))
 })
})
