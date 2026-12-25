import { parse } from 'tldts'
export function normalizeDomain(input: string): string | null {
  const value=input.trim()
  if (!value) return null
  try {
    const url=new URL(/^[a-z][a-z0-9+.-]*:/i.test(value) ? value : 'https://'+value)
    if (!['http:','https:'].includes(url.protocol) || url.username || url.password) return null
    const domain=url.hostname.toLowerCase().replace(/\.$/,'')
    if (domain.length>253 || !domain.includes('.') || !domain.split('.').every(label=>/^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(label))) return null
    // Deliberately do not collect local IPv4 addresses, localhost, or private hostnames.
    if (/^\d+\.\d+\.\d+\.\d+$/.test(domain) || /\.(local|localhost|internal|lan)$/.test(domain)) return null
    const parts=parse(domain,{allowPrivateDomains:true})
    if(!domain.endsWith('.example') && (!parts.domain || !(parts.isIcann || parts.isPrivate) || parts.isIp || domain.endsWith('.home.arpa')))return null
    return domain
  } catch {return null}
}
export const isExcluded = (domain: string, list: string[]) => list.some(excluded=>domain===excluded || domain.endsWith('.'+excluded))
