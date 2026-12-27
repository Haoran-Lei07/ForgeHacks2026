import type { Monitoring, Alert, Check, Origin } from './services/forgeClient'

export type Status = 'No known issues' | 'Needs attention' | 'At risk' | 'Not checked yet' | 'Monitoring'
export type Severity = 'Critical' | 'High' | 'Medium' | 'Low' | 'Unknown'
export type IncidentType = 'Data breach' | 'Malware' | 'Phishing' | 'Certificate problem'
export interface Site {
  domain: string
  watchId?: string
  coverage?: 'mapped' | 'exact_only'
  favicon: string | null // only a packaged path; never a remote favicon URL
  firstVisit: string | null
  lastVisit: string | null
  lastChecked: string | null
  status: Status
  hasAccount: boolean
  addedAt: string
  visitHistory: string[]
  signalDays?: Partial<Record<"settings"|"personal"|"login",number[]>>
}
export interface Incident {
  id: string
  site: string
  type: IncidentType
  severity: Severity
  happenedAt: string
  disclosedAt: string
  dataExposed: string[]
  sourceLink: string
  resolved: boolean
  description: string
  report?: Alert['report']
  sources?: Alert['sources']
  feedback?: Alert['status']
  backendDemo?: boolean
  engine?: string
  title?: string
}
export interface Settings {
  consented: boolean
  mode: 'automatic' | 'manual'
  paused: boolean
  frequency: 'daily' | 'weekly' | 'monthly'
  notifications: boolean
  excludedDomains: string[]
  retention: 30 | 90 | 365 | 0
  theme: 'light' | 'dark' | 'system'
}
export type DemoUser = 'demo-a' | 'demo-b'
export type Identity = DemoUser | `account:${string}`
export interface BackendState {
  user: Identity
  monitoring?: Monitoring
  aliases: Record<string, string>
  sourceHealth: 'ok' | 'failed' | 'partial' | 'stale' | 'unavailable'
  lastSuccess: string | null
  error: string | null
  checks: Record<string, Check | null>
  pendingBatch?: { domains: string[]; origin: Origin; key: string }
  rejected?: string[]
}
export interface WatchState {
  sites: Site[]
  incidents: Incident[]
  settings: Settings
  lastFullCheck: string | null
  onboarded: boolean
  demo: boolean
  demoMonitoring?: Monitoring
  backend?: BackendState
}
