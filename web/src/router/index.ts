import Vue from 'vue'

export const deviceTabs = ['overview', 'firmware', 'hardware', 'connection', 'logs', 'advanced'] as const
export type DeviceTab = typeof deviceTabs[number]
export type Page = 'devices' | 'device' | 'add-device' | 'klipper' | 'activity' | 'history' | 'profiles' | 'profile-editor' | 'login' | 'review' | 'not-found'
export interface Route { page: Page; id?: string; tab?: DeviceTab; review?: 'confirmation' | 'update' | 'bulk'; path: string }
const pages = new Set(['devices', 'add-device', 'klipper', 'activity', 'history', 'profiles', 'login'])

export function parseRoute(hash: string): Route {
  const raw = hash.replace(/^#/, '').replace(/^\//, '') || 'devices'
  if (raw === 'overview' || raw === 'settings') return { page: 'devices', path: 'devices' }
  try {
    const parts = raw.split('/').map(decodeURIComponent)
    if (parts.some(value => !value || /[\/#?\\\u0000-\u001f]/.test(value))) return { page: 'not-found', path: raw }
    const [page, id, tab] = parts
    if (page === 'devices' && id && parts.length <= 3 && (!tab || deviceTabs.includes(tab as DeviceTab)))
      return { page: 'device', id, tab: (tab || 'overview') as DeviceTab, path: `devices/${encodeURIComponent(id)}/${tab || 'overview'}` }
    if (page === 'activity' && id && parts.length === 2) return { page: 'activity', id, path: `activity/${encodeURIComponent(id)}` }
    if (page === 'profiles' && id && parts.length === 2) return { page: 'profile-editor', id, path: `profiles/${encodeURIComponent(id)}` }
    if (page === 'review' && ['confirmation', 'update', 'bulk'].includes(id) && parts.length === 2)
      return { page: 'review', review: id as Route['review'], path: raw }
    if (pages.has(page) && parts.length === 1) return { page: page as Page, path: page }
  } catch { /* Invalid percent encoding must not become an API target. */ }
  return { page: 'not-found', path: raw }
}

export function devicePath(id: string, tab: DeviceTab = 'overview'): string { return `devices/${encodeURIComponent(id)}/${tab}` }

export class HashRouter {
  state = Vue.observable({ route: parseRoute('') })
  private sync = () => {
    const next = parseRoute(window.location.hash)
    if (next.page === 'devices' && /^(#\/?)?(overview|settings)?$/.test(window.location.hash))
      window.history.replaceState(null, '', window.location.pathname + window.location.search + '#/devices')
    if (next.path !== this.state.route.path || next.page !== this.state.route.page) this.state.route = next
  }
  start() { this.sync(); window.addEventListener('hashchange', this.sync) }
  stop() { window.removeEventListener('hashchange', this.sync) }
  go(path: string, replace = false) {
    const route = parseRoute(path)
    if (route.page === 'not-found') throw new Error('Unsupported application route')
    const hash = '#/' + route.path
    if (window.location.hash !== hash) {
      if (replace) window.history.replaceState(null, '', window.location.pathname + window.location.search + hash)
      else window.location.hash = hash
    }
    this.sync()
  }
}
