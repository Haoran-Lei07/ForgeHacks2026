import { paths, rankSignal } from '../../../shared/discovery'
import type { Site } from '../types'

const day = 86400000
const dayNumber = (ms:number) => Math.floor(ms/day)
const tags = ['settings','login','personal'] as const

export function pruneSignals(site:Site, cutoff:number) {
  if(!site.signalDays)return undefined
  return Object.fromEntries(tags.map(tag=>[tag,(site.signalDays?.[tag]??[]).filter(d=>d*day>=cutoff)]))
}

// Only day buckets for allowlisted signals survive. No paths, queries or page text.
export function recordSignal(site:Site,input:string) {
  if(site.watchId || !Object.hasOwn(paths,site.domain))return site
  try {
    const url=new URL(input)
    if(url.port)return site
    const tag=tags.find(k=>paths[site.domain][k]?.test(url.pathname))
    if(!tag)return site
    const today=dayNumber(Date.now())
    const days=site.signalDays?.[tag]??[]
    return {...site,signalDays:{...site.signalDays,[tag]:[today,...days.filter(d=>d<today && d>today-90)]}}
  } catch { return site }
}

export function suggestion(site:Site) {
  if(site.watchId||!site.lastVisit)return null
  const today=dayNumber(Date.now())
  const recent=(d:number)=>today-d<90
  const count=(tag:typeof tags[number])=>site.signalDays?.[tag]?.filter(recent).length??0
  const result=rankSignal({
    domain:site.domain, activeDays:new Set(site.visitHistory.map(v=>dayNumber(Date.parse(v))).filter(recent)).size,
    lastSeenDaysAgo:today-dayNumber(Date.parse(site.lastVisit)),loginDays:count('login'),
    accountSettingsDays:count('settings'),personalAreaDays:count('personal')
  })
  return result.score>=35 ? (result.tier==='recommended'?'Recommended':'Review suggestion') : null
}
