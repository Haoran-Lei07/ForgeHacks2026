import { useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { auth, signOut } from '../services/account'
import { siteWatch } from '../services/siteWatch'
import type { Identity } from '../types'
import { Brand } from './shared'

function Credentials(){
  const [signup,setSignup]=useState(false)
  const [pending,setPending]=useState(false)
  const [message,setMessage]=useState('')
  async function submit(event:FormEvent<HTMLFormElement>){
    event.preventDefault()
    if(pending)return
    const fields=new FormData(event.currentTarget)
    const input={email:String(fields.get('email')).trim(),password:String(fields.get('password'))}
    setPending(true)
    setMessage('')
    try{
      const result=signup?await auth().signUp(input):await auth().signInWithPassword(input)
      if(result.error){
        setMessage(result.error.status===429?'Too many attempts. Please wait before trying again.':
          signup?'Could not create your account. Check your email and password requirements.':
          'Sign-in failed. Check your email, password and email confirmation.')
      }else if(!result.data.session){
        setSignup(false)
        setMessage('Check your email for a confirmation link, then return here to sign in.')
      }
    }catch{setMessage('Unable to reach the sign-in service. Please try again.')}
    finally{setPending(false)}
  }
  return <form onSubmit={submit} className="grid gap-4">
    <h1 className="text-xl font-semibold">{signup?'Create account':'Sign in'}</h1>
    <p className="text-sm">Your watchlist and alerts follow your account. Sign in separately on the web and in the extension.</p>
    <label>Email<input required type="email" className="field w-full" name="email" autoComplete="email"/></label>
    <label>Password<input required type="password" className="field w-full" name="password"
      minLength={signup?8:undefined} key={String(signup)} autoComplete={signup?'new-password':'current-password'}/></label>
    {signup&&<p className="text-sm">Use at least 8 characters. Check your inbox to confirm your email, then sign in here.</p>}
    {message&&<p role="status">{message}</p>}
    <button disabled={pending} className="btn primary">{pending?'Please wait…':signup?'Create account':'Sign in'}</button>
    <button disabled={pending} type="button" className="text-link" onClick={()=>{setSignup(!signup);setMessage('')}}>
      {signup?'Already registered? Sign in':'Create an account'}
    </button>
  </form>
}

export default function AccountGate({children}:{children:ReactNode}){
  const [identity,setIdentity]=useState<Identity|null|undefined>()
  const [ready,setReady]=useState<Identity>()
  const [problem,setProblem]=useState('')
  const [retry,setRetry]=useState(0)
  useEffect(()=>{
    const {data:{subscription}}=auth().onAuthStateChange((_,session)=>{
      setIdentity(session?('account:'+session.user.id) as Identity:null)
      if(!session)setReady(undefined)
    })
    return ()=>subscription.unsubscribe()
  },[])
  useEffect(()=>{
    let active=true
    setProblem('')
    if(identity===undefined)return
    // Keep network and storage work outside the auth client's event lock.
    const timer=setTimeout(async()=>{
      try{
        if(!identity){await siteWatch.clearAccount();return}
        await siteWatch.connectBackend(identity)
        if(active)setReady(identity)
      }catch(e){if(active)setProblem(e instanceof Error?e.message:'Connection failed.')}
    },0)
    return ()=>{active=false;clearTimeout(timer)}
  },[identity,retry])
  if(identity&&identity===ready)return <div key={identity}>{children}</div>
  return <main className="card panel grid gap-5" style={{width:'min(400px, 92vw)',minWidth:300,margin:'5vh auto'}}>
    <Brand/>
    {problem?<><p role="alert">{problem}</p>
      <button className="btn primary" onClick={()=>setRetry(n=>n+1)}>Retry</button>
      {identity&&<button className="text-link" onClick={()=>void signOut().catch(()=>setProblem('Unable to sign out. Try again.'))}>Sign out</button>}</>:
      identity===null?<Credentials/>:<p role="status">Connecting to SiteWatch…</p>}
  </main>
}
