export type Status = 'No known issues' | 'Needs attention' | 'At risk' | 'Not checked yet'
export type Severity = 'Critical' | 'High' | 'Medium' | 'Low'
export type IncidentType = 'Data breach' | 'Malware' | 'Phishing' | 'Certificate problem'
export interface Site {
  domain: string
  favicon: string | null // only a packaged path; never a remote favicon URL
  firstVisit: string | null
  lastVisit: string | null
  lastChecked: string | null
  status: Status
  hasAccount: boolean
  addedAt: string
  visitHistory: string[]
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
export interface WatchState {
  sites: Site[]
  incidents: Incident[]
  settings: Settings
  lastFullCheck: string | null
  onboarded: boolean
  demo: boolean
}
