import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { auth, signOut } from '../services/account'
import { siteWatch } from '../services/siteWatch'
import type { Identity } from '../types'
import { MailCheck, Mail, AlertCircle, Info, Eye, EyeOff, ArrowRight, RefreshCw, LoaderCircle, ShieldCheck } from 'lucide-react'
import { Brand } from './shared'

type VerificationFeedback = 'returned' | 'error'

function Credentials({onAuthenticated,verification}:{onAuthenticated:(id:string)=>void,verification?:VerificationFeedback}){
  const [signup,setSignup]=useState(false)
  const [pending,setPending]=useState(false)
  const [message,setMessage]=useState(verification==='error'?'This confirmation link could not be used. Request a new email using the address you registered with.':'')
  const [email,setEmail]=useState('')
  const [confirmation,setConfirmation]=useState(false)
  const [notice,setNotice]=useState(verification==='returned'?'Returned from the confirmation link. Sign in with your email and password to continue.':'')
  const [showPassword,setShowPassword]=useState(false)

  function resetFeedback(){setMessage('');setNotice('')}
  function changeMode(next:boolean){
    setSignup(next);setConfirmation(false);setShowPassword(false);resetFeedback()
  }

  async function submit(event:FormEvent<HTMLFormElement>){
    event.preventDefault()
    if(pending)return
    const fields=new FormData(event.currentTarget)
    const input={email:email.trim(),password:String(fields.get('password'))}
    setPending(true);resetFeedback()
    try{
      const result=signup?await auth().signUp(input):await auth().signInWithPassword(input)
      if(result.error){
        setMessage(result.error.status===429?'Too many attempts. Please wait before trying again.':
          signup?'Could not create your account. Check your email and password requirements.':
          result.error.code==='email_not_confirmed'?'Sign-in failed. Confirm your email using the link in your inbox.':
          'Sign-in failed. Check your email and password.')
      }else if(signup){
        // Registration is never an authorization to enter the app.
        if(result.data.session)await signOut()
        setConfirmation(true);setSignup(false);setShowPassword(false)
      }else if(result.data.session?.access_token && result.data.session.user.id){
        onAuthenticated(result.data.session.user.id)
      }else setMessage('Sign-in failed. No authenticated session was returned.')
    }catch{setMessage('Unable to complete authentication. Please try again.')}
    finally{setPending(false)}
  }
  async function resend(){
    if(pending)return
    if(!confirmation){
      const field=document.getElementById('auth-email') as HTMLInputElement|null
      if(!field?.reportValidity())return
    }
    setPending(true);resetFeedback()
    try{
      const {error}=await auth().resend({type:'signup',email:email.trim()})
      if(error)throw error
      setNotice('Confirmation email requested. Check your inbox.')
      setConfirmation(true);setSignup(false);setShowPassword(false)
    }catch{setMessage('Could not resend the email. Wait a minute and try again.')}
    finally{setPending(false)}
  }
  const feedback=<>
    {message&&<div className="auth-error" role="alert"><AlertCircle size={18} aria-hidden="true"/><span>{message}</span></div>}
    {notice&&<div className="auth-notice" role="status"><Info size={18} aria-hidden="true"/><span>{notice}</span></div>}
  </>
  if(confirmation)return <section className="auth-form auth-verification" aria-labelledby="auth-title" aria-busy={pending}>
    <header className="auth-heading">
      <div className="auth-symbol"><MailCheck size={26} aria-hidden="true"/></div>
      <h1 id="auth-title">Check your inbox</h1>
      <p className="auth-copy">Check your email for a confirmation link. Open it, then return here to sign in.</p>
    </header>
    <div className="auth-address">
      <Mail size={19} aria-hidden="true"/>
      <div><span>Confirmation email</span><strong>{email.trim()}</strong></div>
      <button className="text-link" disabled={pending} onClick={()=>changeMode(true)}>Edit<span className="auth-sr-only"> email address</span></button>
    </div>
    {feedback}
    <div className="auth-actions">
      <button className="btn primary wide" disabled={pending} onClick={()=>changeMode(false)}>Back to sign in <ArrowRight size={17} aria-hidden="true"/></button>
      <button className="btn secondary wide" disabled={pending} onClick={()=>void resend()}>{pending?<LoaderCircle size={17} className="spin" aria-hidden="true"/>:<RefreshCw size={16} aria-hidden="true"/>}{pending?'Sending…':'Resend verification email'}</button>
    </div>
    <div className="auth-help"><Info size={16} aria-hidden="true"/><div><strong>Didn't get the email?</strong><p>Check spam or junk. For local accounts, keep SiteWatch running when you open the link.</p></div></div>
  </section>
  return <form onSubmit={submit} className="auth-form" aria-labelledby="auth-title" aria-busy={pending}>
    <header className="auth-heading">
      <h1 id="auth-title">{signup?'Create your account':'Welcome back'}</h1>
      <p className="auth-copy">{signup?'Start monitoring the websites you use.':'Sign in to manage your watchlist and security alerts.'}</p>
    </header>
    <div className="auth-fields">
      <div className="auth-field">
        <label htmlFor="auth-email">Email</label>
        <input id="auth-email" required type="email" className="field" placeholder="you@example.com" name="email" autoComplete="email" value={email} onChange={e=>setEmail(e.target.value)} disabled={pending}/>
      </div>
      <div className="auth-field">
        <label htmlFor="auth-password">Password</label>
        <div className="auth-password">
          <input id="auth-password" required type={showPassword?'text':'password'} className="field" name="password" placeholder={signup?'At least 8 characters':'Enter your password'} disabled={pending}
            minLength={signup?8:undefined} key={String(signup)} autoComplete={signup?'new-password':'current-password'} aria-describedby={signup?'auth-password-hint':undefined}/>
          <button type="button" className="auth-reveal" aria-label={showPassword?'Hide password':'Show password'} aria-pressed={showPassword} disabled={pending} onClick={()=>setShowPassword(v=>!v)}>
            {showPassword?<EyeOff size={19} aria-hidden="true"/>:<Eye size={19} aria-hidden="true"/>}
          </button>
        </div>
        {signup&&<p id="auth-password-hint" className="auth-hint">At least 8 characters. Use a unique password.</p>}
      </div>
    </div>
    {signup&&<div className="auth-confirmation-note"><Mail size={17} aria-hidden="true"/><span>We'll send you an email to confirm your account.</span></div>}
    {feedback}
    <div className="auth-actions">
      <button disabled={pending} className="btn primary wide">{pending?<LoaderCircle size={18} className="spin" aria-hidden="true"/>:null}{pending?'Please wait…':signup?'Create account':'Sign in'}{!pending&&<ArrowRight size={17} aria-hidden="true"/>}</button>
      {!signup&&<button disabled={pending} type="button" className="text-link auth-resend" onClick={()=>void resend()}>Resend verification email</button>}
    </div>
    <div className="auth-switch">
      <span>{signup?'Already have an account?':'New to SiteWatch?'}</span>
      <button disabled={pending} type="button" className="text-link" onClick={()=>changeMode(!signup)}>{signup?'Sign in instead':'Create an account'}</button>
    </div>
  </form>
}

export default function AccountGate({children,verification}:{children:ReactNode,verification?:VerificationFeedback}){
  const [identity,setIdentity]=useState<Identity|null|undefined>()
  const [verificationFeedback,setVerificationFeedback]=useState(verification)
  const [ready,setReady]=useState<Identity>()
  const [problem,setProblem]=useState('')
  const [retry,setRetry]=useState(0)
  const accepted=useRef<string|null>(null)
  function authorize(id:string){setVerificationFeedback(undefined);accepted.current=id;setReady(undefined);setIdentity(('account:'+id) as Identity)}
  useEffect(()=>{
    const {data:{subscription}}=auth().onAuthStateChange((event,session)=>{
      if(!session){accepted.current=null;setIdentity(null);setReady(undefined);return}
      if(event==='INITIAL_SESSION' && session.access_token){accepted.current=session.user.id;setIdentity(('account:'+session.user.id) as Identity);return}
      if(accepted.current!==session.user.id){accepted.current=null;setIdentity(null);setReady(undefined)}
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
  const popup=location.pathname.endsWith('/popup.html')
  return <main className={'auth-page'+(popup?' auth-page--popup':'')}>
    <div className="auth-shell">
      <div className="auth-brand"><Brand/></div>
      <div className="auth-card">
        {problem?<section className="auth-form">
          <header className="auth-heading"><div className="auth-symbol"><AlertCircle size={26} aria-hidden="true"/></div><h1>Could not connect</h1><p className="auth-copy">SiteWatch could not finish connecting to your account.</p></header>
          <div className="auth-error" role="alert"><AlertCircle size={18} aria-hidden="true"/><span>{problem}</span></div>
          <div className="auth-actions">
            <button className="btn primary wide" onClick={()=>setRetry(n=>n+1)}>Retry</button>
            {identity&&<button className="btn secondary wide" onClick={()=>void signOut().catch(()=>setProblem('Unable to sign out. Try again.'))}>Sign out</button>}
          </div>
        </section>:identity===null?<Credentials onAuthenticated={authorize} verification={verificationFeedback}/>:<section className="auth-loading" role="status"><div className="auth-symbol"><LoaderCircle size={27} className="spin" aria-hidden="true"/></div><h1>Connecting to SiteWatch…</h1><p className="auth-copy">Checking your account connection.</p></section>}
      </div>
      <footer className="auth-footer"><ShieldCheck size={16} aria-hidden="true"/><span>{popup?'Sign in separately on the web dashboard.':'Sign in separately in the Chrome extension.'}</span></footer>
    </div>
  </main>
}
