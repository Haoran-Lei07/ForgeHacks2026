import type { Incident, Site, WatchState } from '../types'

export const daysAgo = (days: number, hours = 0) => new Date(Date.now() - (days * 24 + hours) * 3600000).toISOString()
export const defaultState = (): WatchState => ({
  sites: [], incidents: [], lastFullCheck: null, onboarded: false, demo: false,
  settings: {consented:false, mode:'manual', paused:false, frequency:'daily', notifications:true, excludedDomains:[], retention:90, theme:'system'},
})
const sampleSite = (domain: string, first: number, last: number, status: Site['status'], account: boolean, favicon: string): Site => ({
  domain, favicon: 'icons/' + favicon + '.png', firstVisit: daysAgo(first), lastVisit: daysAgo(last), lastChecked: status === 'Not checked yet' ? null : daysAgo(0, 3), status, hasAccount:account, addedAt:daysAgo(first),
  visitHistory: [...new Set([last, Math.min(first,last+3), Math.min(first,last+7), first])].map(d=>daysAgo(d))
})
export function demoState(): WatchState {
  const sites = [
    sampleSite('northstar-shop.example',42,1,'At risk',true,'northstar'),
    sampleSite('cloudnote.example',24,2,'Needs attention',true,'cloudnote'),
    sampleSite('riverbank.example',60,12,'At risk',true,'riverbank'),
    sampleSite('trailpost.example',32,0,'No known issues',false,'trailpost'),
    sampleSite('studioatlas.example',21,3,'No known issues',true,'studioatlas'),
    sampleSite('harbornews.example',12,4,'No known issues',false,'harbornews'),
    sampleSite('bookhaven.example',5,1,'No known issues',false,'bookhaven'),
    sampleSite('meadowmail.example',14,0,'No known issues',true,'meadowmail'),
    sampleSite('pixelgarden.example',1,1,'Not checked yet',false,'pixelgarden'),
    sampleSite('lumenworks.example',1,0,'Not checked yet',false,'lumenworks')
  ]
  const incidents: Incident[] = [
    {id:'demo-1',site:sites[0].domain,type:'Data breach',severity:'High',happenedAt:daysAgo(6),disclosedAt:daysAgo(1),dataExposed:['Email addresses','Password hashes','Billing addresses'],sourceLink:'https://advisories.sitewatch.example/northstar',resolved:false,description:'A fictional retailer reported unauthorized access to a customer database. Password hashes and contact information were listed as potentially exposed.'},
    {id:'demo-2',site:sites[2].domain,type:'Phishing',severity:'Critical',happenedAt:daysAgo(3),disclosedAt:daysAgo(2),dataExposed:['Potential credential exposure (not confirmed)'],sourceLink:'https://advisories.sitewatch.example/riverbank',resolved:false,description:'A fictional financial portal was flagged for a credential-harvesting page. Exposure has not been confirmed.'},
    {id:'demo-3',site:sites[1].domain,type:'Certificate problem',severity:'Medium',happenedAt:daysAgo(2,4),disclosedAt:daysAgo(0,8),dataExposed:['No exposure reported'],sourceLink:'https://advisories.sitewatch.example/cloudnote',resolved:false,description:'A fictional certificate expired, preventing clients from verifying the connection reliably.'},
    {id:'demo-4',site:sites[3].domain,type:'Malware',severity:'High',happenedAt:daysAgo(22),disclosedAt:daysAgo(19),dataExposed:['No exposure reported'],sourceLink:'https://advisories.sitewatch.example/trailpost',resolved:true,description:'A fictional site previously served a malicious download. The advisory remains available for reference.'}
  ]
  return {...defaultState(),sites,incidents,demo:true,onboarded:true,lastFullCheck:daysAgo(0,3)}
}
