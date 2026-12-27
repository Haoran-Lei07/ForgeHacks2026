/// <reference types="vite/client" />
import { AuthClient } from '@supabase/auth-js'
import type { Identity } from '../types'

export const accounts = import.meta.env.MODE === 'accounts'
export const publicDemo = import.meta.env.MODE === 'public-demo'
export const accountOrigin = import.meta.env.VITE_SITEWATCH_API_ORIGIN
const project = import.meta.env.VITE_SUPABASE_URL
const key = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY
export const cacheKey = publicDemo ? 'sitewatch-public-demo-v1' : accounts ? 'sitewatch-accounts:'+project+':'+accountOrigin : 'sitewatch-v1'
let instance: InstanceType<typeof AuthClient> | undefined

export function auth(){
  if(!accounts || typeof window==='undefined') throw new Error('Account login unavailable')
  return instance ??= new AuthClient({
    url: project+'/auth/v1',
    headers: {apikey:key},
    storageKey:'sitewatch-auth:'+project,
    persistSession:true, autoRefreshToken:true, detectSessionInUrl:false,
  })
}

export async function bearer(user:Identity){
  if(!accounts) return user==='demo-a'||user==='demo-b' ? user : ''
  const {data:{session},error}=await auth().getSession()
  if(error || !session || user!=='account:'+session.user.id) return ''
  return session.access_token
}
export async function signOut(){
  const {error}=await auth().signOut({scope:'local'})
  if(error) throw new Error('Could not sign out. Check your connection and retry.')
}
