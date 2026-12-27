import type { BackendState, Identity, Incident, Site, Status, WatchState } from '../types'
import { createForgeClient, ForgeError, type Alert, type Origin } from './forgeClient'

// The feed can only supply a catalog identifier, never the link destination.
export function bulletinUrl(id?:string|null):string|null{
  if(!id||!/^[A-Za-z0-9_-]+$/.test(id))return null
  return 'https://haveibeenpwned.com/Breach/'+id
}

import { accounts, accountOrigin, bearer, publicDemo } from './account'
export const API_ORIGIN = accounts ? accountOrigin : 'http://127.0.0.1:8000'
export const apiFor = (user: Identity) => {
  if(publicDemo) throw new Error('The public demo never connects to a backend.')
  return createForgeClient(API_ORIGIN, () => bearer(user))
}
class ModeChanged extends Error {}
export function friendlyError(error: unknown): string {
  if(error instanceof ModeChanged)return error.message
  if (error instanceof ForgeError) {
    const messages: Record<number, string> = {
      401: accounts?'Session rejected. Sign out and sign in again.': 'Backend identity not accepted. Reconnect to the local demo.',
      404: 'This record no longer exists. Refresh the watchlist.',
      409: 'Submission conflict. Try adding the domain again.',
      422: 'The backend rejected the domain or request.',
      429: 'Too many requests. Wait a minute before trying again.',
    }
    return messages[error.status] ?? ('Backend request failed (HTTP ' + error.status + ').')
  }
  return accounts?'Could not reach the SiteWatch API. Check the server and allowed web origin.':'Could not reach the backend. Start the local demo on port 8000 and check the preview origin.'
}
export function blankSite(domain: string, visited = false): Site {
  const stamp = new Date().toISOString()
  return {domain, favicon:null, firstVisit:visited?stamp:null, lastVisit:visited?stamp:null,
    lastChecked:null, status:'Not checked yet', hasAccount:false, addedAt:stamp,
    visitHistory:visited?[stamp]:[]}
}
export function canonical(domain: string, backend?: BackendState): string {
  return backend && Object.hasOwn(backend.aliases, domain) ? backend.aliases[domain] : domain
}
export function mapAlert(alert: Alert, domain: string): Incident {
  const severity = alert.report.severity
  return {
    id: alert.id, site: domain, type: 'Data breach',
    severity: ({critical:'Critical',high:'High',medium:'Medium',low:'Low',unknown:'Unknown'} as const)[severity],
    happenedAt: alert.incident.occurred_on, disclosedAt: alert.incident.published_at,
    dataExposed: alert.report.status==='partial'
      ? [...new Set(alert.report.citations?.map(ref=>ref.field.replaceAll('_',' ')))]
      : alert.incident.data_classes, sourceLink: '',
    resolved: alert.status !== 'unread', feedback: alert.status,
    description: alert.report.notification_title, title: alert.incident.title,
    report: alert.report, sources: alert.sources, backendDemo: alert.demo, engine: alert.engine,
  }
}
function statusFor(incidents: Incident[]): Status {
  // Feedback acknowledges an alert; it does not establish remediation.
  const relevant=incidents.filter(i=>i.feedback!=='not_relevant')
  if (relevant.some(i => i.severity === 'Critical' || i.severity === 'High')) return 'At risk'
  if (relevant.length) return 'Needs attention'
  return 'Monitoring'
}
export function newBackend(user: Identity): BackendState {
  return {user, aliases:{}, sourceHealth:'unavailable', lastSuccess:null, error:null, checks:{}}
}
export async function fetchSnapshot(state: WatchState): Promise<WatchState> {
  const backend = state.backend!
  const api = apiFor(backend.user)
  const [watchlist, aliases] = await Promise.all([api.watchlist(), api.aliases()])
  const nextBackend = {...backend, aliases, checks:{...backend.checks}, error:null,
    monitoring:watchlist.monitoring,sourceHealth:watchlist.source_health,lastSuccess:watchlist.last_success_at}
  // Check status and the inbox are independent: done can still mean reports pending.
  for (const [id, previous] of Object.entries(nextBackend.checks)) {
    if (watchlist.monitoring && previous?.status==='done' && !previous.pending_reports) {delete nextBackend.checks[id];continue}
    if (previous && previous.status==='done' && !previous.pending_reports && !previous.held_reports && !previous.failed_reports) continue
    try { nextBackend.checks[id] = await api.check(id) }
    catch (e) {
      if (e instanceof ForgeError && e.status === 404) delete nextBackend.checks[id]
      else throw e
    }
  }
  const alerts: Alert[] = []
  let cursor: string | null = null
  const seen = new Set<string>()
  do {
    const page = await api.alerts(cursor, 100)
    alerts.push(...page.items)
    cursor = page.next_cursor
    if (cursor && seen.has(cursor)) throw new Error('Invalid inbox cursor')
    if (cursor) seen.add(cursor)
  } while (cursor)
  // A restart in another mode can happen between the two reads.
  if(watchlist.monitoring && alerts.some(a=>a.engine!==watchlist.monitoring?.engine)) {
    throw new ModeChanged('Monitoring mode changed. Refresh to load the matching inbox.')
  }
  const watches = new Map(watchlist.items.map(w => [w.id, w]))
  const incidents = alerts.flatMap(a => {
    const watch = watches.get(a.watch_id)
    if (!watch || !a.report || a.incident.revision!==a.report.revision) return []
    const report=a.report
    if (report.status==='partial') {
      if (report.schema_version!=='2.0' || !report.scope_notes?.length || !report.claims?.length ||
          !report.plan?.length || report.confidence!=='limited' ||
          !report.claims.every((claim,i)=>report.citations?.some(ref=>{
            const source=a.sources.find(s=>s.id===ref.source_id)
            return ref.claim_index===i && claim.evidence_ids.includes(ref.source_id) &&
              ref.offset_unit==='unicode_code_point' && ref.verdict==='exposed' && source &&
              Number.isInteger(ref.start) && Number.isInteger(ref.end) &&
              ref.start>=0 && ref.start<ref.end && ref.end<=Array.from(source.excerpt).length
          }))) return []
    } else if (report.status!=='verified') return []
    return [mapAlert(a, watch.domain)]
  })
  const stamp = new Date().toISOString()
  const sites: Site[] = watchlist.items.map(w => {
    const old = state.sites.find(s => s.watchId === w.id) ??
      state.sites.find(s => !s.watchId && canonical(s.domain, nextBackend) === w.domain)
    return {...(old ?? blankSite(w.domain)), domain:w.domain, watchId:w.id, coverage:w.coverage,
      addedAt:w.created_at, status:statusFor(incidents.filter(i => i.site === w.domain)),
      lastChecked:stamp}
  })
  // Local automatic candidates are never uploaded without confirmation.
  const local = state.sites.filter(s => !s.watchId && !sites.some(w => w.domain === canonical(s.domain,nextBackend)))
  return {...state, sites:[...sites,...local], incidents, backend:nextBackend, lastFullCheck:stamp}
}
export async function safeSnapshot(state: WatchState): Promise<WatchState> {
  try { return await fetchSnapshot(state) }
  catch (e) { return {...state, backend:{...state.backend!, error:friendlyError(e)}} }
}
export async function submitBatch(state: WatchState, domains: string[], origin: Origin,
  persist: (value: WatchState) => Promise<void>): Promise<WatchState> {
  const backend = state.backend!
  const previous = backend.pendingBatch
  const key = previous && previous.origin === origin &&
    JSON.stringify(previous.domains) === JSON.stringify(domains) ? previous.key : crypto.randomUUID()
  // Persist before POST so a manual retry after a network failure uses the same key.
  let staged: WatchState = {...state, backend:{...backend, pendingBatch:{domains,origin,key}, rejected:[]}}
  await persist(staged)
  try {
    const batch = await apiFor(backend.user).add(domains, origin, key)
    if (!batch.items.length && batch.rejected.length) {
      const rejected=batch.rejected.map(r=>domains[r.index])
      staged={...staged, backend:{...staged.backend!,pendingBatch:undefined,rejected}}
      await persist(staged)
      throw new ForgeError(422)
    }
    const checks = {...backend.checks}
    if (batch.check_id) checks[batch.check_id] = null
    const added = batch.items.map(w => ({...(state.sites.find(s => canonical(s.domain, backend) === w.domain) ?? blankSite(w.domain)),
      domain:w.domain, watchId:w.id, coverage:w.coverage, status:'Monitoring' as const}))
    const sites = [...state.sites.filter(s => !added.some(w => w.watchId === s.watchId || w.domain === canonical(s.domain,backend))),...added]
    staged = {...staged, sites, backend:{...staged.backend!,pendingBatch:undefined,checks,
      rejected:batch.rejected.map(r => domains[r.index])}}
    await persist(staged)
    return safeSnapshot(staged)
  } catch (e) {
    if (e instanceof ForgeError && [401,409,422].includes(e.status) && !staged.backend?.rejected?.length)
      await persist({...staged,backend:{...staged.backend!,pendingBatch:undefined}})
    throw new Error(friendlyError(e))
  }
}
