import {siteWatch} from './services/siteWatch'
chrome.runtime.onInstalled.addListener(details=>{
  if(details.reason==='install') void chrome.tabs.create({url:chrome.runtime.getURL('onboarding.html')})
})
// Only receives URL changes; never queries browser history or reads page content.
chrome.tabs.onUpdated.addListener((_id,change,tab)=>{
  if(change.url && !tab.incognito && tab.active) void siteWatch.recordVisit(change.url,tab.incognito).catch(console.error)
})
chrome.tabs.onActivated.addListener(({tabId})=>{
  void chrome.tabs.get(tabId).then(tab=>{
    if(tab.url&&!tab.incognito)return siteWatch.recordVisit(tab.url,tab.incognito)
  }).catch(()=>{})
})
chrome.permissions.onRemoved.addListener(p=>{
 if(p.permissions?.includes('tabs'))void siteWatch.updateSettings({consented:false,mode:'manual',paused:false})
})
