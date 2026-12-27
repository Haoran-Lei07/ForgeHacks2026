import React from 'react'
import { createRoot } from 'react-dom/client'
import { AppProvider, StatePanel, useApp } from './components/shared'
import Dashboard from './screens/Dashboard'
import Onboarding from './screens/Onboarding'
import Popup from './screens/Popup'
import './styles.css'
import AccountGate from './components/AccountGate'
import {accounts,publicDemo} from './services/account'
// Email verification opens the website. Never import a session from a link.
let verification:'returned'|'error'|undefined
if(accounts){
  const fragment=new URLSearchParams(location.hash.slice(1))
  const query=new URLSearchParams(location.search)
  if(fragment.has('error')||query.has('error'))verification='error'
  else if(fragment.has('access_token')||fragment.has('refresh_token'))verification='returned'
  if(verification||query.has('code')||query.has('token_hash')){
    history.replaceState(null,'',location.pathname)
  }
}
function App(){
 const {state,loading,reload}=useApp()
 const path=location.pathname
 if(path.endsWith('popup.html'))return <Popup/>
 if(loading||!state)return <div className="initial-state"><StatePanel kind={loading?'loading':'error'} title={loading?'Loading SiteWatch…':'Could not load SiteWatch'} action={!loading?<button className="btn secondary" onClick={()=>void reload()}>Retry</button>:null}/></div>
 if(!publicDemo&&(path.endsWith('onboarding.html')||!state.onboarded))return <Onboarding onDone={()=>{location.href='./dashboard.html'}}/>
 return <Dashboard/>
}
const app=<AppProvider><App/></AppProvider>
createRoot(document.getElementById('root')!).render(<React.StrictMode>{accounts?<AccountGate verification={verification}>{app}</AccountGate>:app}</React.StrictMode>)
