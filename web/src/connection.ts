import Vue from 'vue'
import { version } from '../package.json'
import { demoFetch } from './demo'

export const idleStates = new Set(['standby', 'complete', 'cancelled', 'error'])
export function apiPrefix(value: string): string {
  if (!/^(\/[A-Za-z0-9_-]+)*$/.test(value)) throw new Error('Invalid Moonraker route prefix')
  return value
}
export const isObject = (value: unknown): value is Record<string, unknown> => !!value && typeof value === 'object' && !Array.isArray(value)

export class MoonrakerConnection {
  state = Vue.observable({ connected: false, needsLogin: false, error: '', hostname: '', hostVersion: '',
    app: '', printState: 'unknown', lastStateAt: 0, protocol: 0, worker: false, notice: '', noticeKind: 'info' })
  private token = ''
  private refreshToken = ''
  private socket: WebSocket | null = null
  private poll: ReturnType<typeof setInterval> | null = null
  private refreshing = false
  private sequence = 0
  private pending = new Map<number, { resolve: (value: unknown) => void; reject: (error: Error) => void; timeout: ReturnType<typeof setTimeout> }>()
  private listeners = new Set<(method: string) => void>()
  prefix = ''
  demo = false
  private get storageKey(): string { return 'mcu-manager-auth:' + this.prefix }

  get blocked(): boolean { return this.demo || !this.state.connected || !idleStates.has(this.state.printState) || Date.now() - this.state.lastStateAt > 8000 }
  onEvent(listener: (method: string) => void): () => void { this.listeners.add(listener); return () => this.listeners.delete(listener) }
  async fetch(path: string, init?: RequestInit): Promise<Response> {
    if (this.demo) return demoFetch(path, init)
    if (!/^\/(machine\/mcu-update-manager\/|server\/extensions\/|machine\/update\/status|printer\/|access\/|server\/info)/.test(path)
      || path.includes('..') || path.includes('\\')) throw new Error('Unsupported Moonraker endpoint')
    const headers = new Headers(init?.headers)
    if (init?.body) headers.set('Content-Type', 'application/json')
    if (this.token) headers.set('Authorization', `Bearer ${this.token}`)
    const result = await fetch(this.prefix + path, { ...init, headers, credentials: 'same-origin', cache: 'no-store', signal: init?.signal ?? AbortSignal.timeout(20000) })
    if (result.status === 401 || result.status === 403) {
      this.state.needsLogin = true
      this.state.connected = false
    }
    return result
  }
  async json<T = Record<string, unknown>>(path: string, init?: RequestInit): Promise<T> {
    const response = await this.fetch(path, init)
    const body: unknown = await response.json()
    if (!response.ok || !isObject(body) || !('result' in body)) {
      const error = isObject(body) && isObject(body.error) ? body.error.message : response.statusText
      throw new Error(typeof error === 'string' ? error : 'Invalid Moonraker response')
    }
    return body.result as T
  }
  private saveTokens(): void {
    try { sessionStorage.setItem(this.storageKey, JSON.stringify({ token: this.token, refresh: this.refreshToken })) } catch { /* Session-only login works without storage. */ }
  }
  async login(username: string, password: string): Promise<void> {
    const data = await this.json<{ token: string; refresh_token: string }>('/access/login', {
      method: 'POST', body: JSON.stringify({ username, password, source: 'moonraker' }),
    })
    this.token = data.token
    this.refreshToken = data.refresh_token
    this.saveTokens()
    this.closeSocket()
    this.state.needsLogin = false
    await this.refresh()
  }
  logout(): void {
    this.token = this.refreshToken = ''
    try { sessionStorage.removeItem(this.storageKey) } catch { /* Nothing persisted. */ }
    this.closeSocket()
    this.state.connected = false
    this.state.needsLogin = true
    this.state.printState = 'unknown'
  }
  private applyStatus(status: unknown): void {
    if (!isObject(status)) return
    const print = isObject(status.print_stats) ? status.print_stats.state : undefined
    const idle = isObject(status.idle_timeout) ? status.idle_timeout.state : undefined
    if (typeof print === 'string') this.state.printState = print
    if (idle === 'printing' || idle === 'paused') this.state.printState = idle
    this.state.lastStateAt = Date.now()
  }
  async refresh(): Promise<void> {
    if (this.refreshing || this.state.needsLogin) return
    this.refreshing = true
    try {
      await this.json('/server/info')
      this.state.connected = true
      this.state.error = ''
      try {
        const info = await this.json<{ hostname: string; software_version: string; app?: string }>('/printer/info')
        this.state.hostname = info.hostname || 'Printer'
        this.state.hostVersion = info.software_version || ''
        this.state.app = info.app || 'Klipper'
        const data = await this.json<{ status: unknown }>('/printer/objects/query?print_stats&idle_timeout')
        this.applyStatus(data.status)
      } catch { this.state.printState = 'unknown' }
      try {
        const protocol = await this.json<{ api_version: number; worker_ready: boolean }>('/machine/mcu-update-manager/protocol')
        this.state.protocol = protocol.api_version
        this.state.worker = protocol.worker_ready === true
      } catch { this.state.protocol = 0; this.state.worker = false }
      if (!this.socket) this.openSocket()
    } catch (error) {
      this.state.connected = false
      this.state.printState = 'unknown'
      this.state.error = error instanceof Error ? error.message : 'Moonraker is unavailable'
      if (this.state.needsLogin && this.refreshToken) {
        try {
          const response = await fetch(this.prefix + '/access/refresh_jwt', { method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ refresh_token: this.refreshToken }), signal: AbortSignal.timeout(10000) })
          const data = await response.json()
          if (!response.ok || !data.result?.token) throw new Error('Session expired')
          this.token = data.result.token
          this.closeSocket()
          this.state.needsLogin = false
          this.saveTokens()
        } catch { this.refreshToken = ''; this.saveTokens() }
      }
    } finally { this.refreshing = false }
  }
  private rpc(method: string, params: unknown): Promise<unknown> {
    return new Promise((resolve, reject) => {
      const socket = this.socket
      if (!socket || socket.readyState !== WebSocket.OPEN) return reject(new Error('WebSocket disconnected'))
      const id = ++this.sequence
      const timeout = setTimeout(() => { this.pending.delete(id); reject(new Error('Moonraker request timed out')) }, 10000)
      this.pending.set(id, { resolve, reject, timeout })
      socket.send(JSON.stringify({ jsonrpc: '2.0', id, method, params }))
    })
  }
  private openSocket(): void {
    const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:'
    const socket = new WebSocket(`${protocol}//${location.host}${this.prefix}/websocket`)
    this.socket = socket
    socket.onopen = async () => {
      try {
        await this.rpc('server.connection.identify', { client_name: 'mcu-update-manager', version, type: 'web',
          url: 'https://github.com/locki-cz/mcu-update-manager', ...(this.token ? { access_token: this.token } : {}) })
        const result = await this.rpc('printer.objects.subscribe', { objects: { print_stats: null, idle_timeout: null } })
        if (isObject(result)) this.applyStatus(result.status)
      } catch { /* HTTP polling remains available when Klipper is disconnected. */ }
    }
    socket.onmessage = event => {
      try {
        const data: unknown = JSON.parse(String(event.data))
        if (!isObject(data)) return
        if (typeof data.id === 'number') {
          const pending = this.pending.get(data.id)
          if (!pending) return
          clearTimeout(pending.timeout)
          this.pending.delete(data.id)
          if (isObject(data.error)) pending.reject(new Error(String(data.error.message || 'Moonraker request failed')))
          else pending.resolve(data.result)
        } else if (typeof data.method === 'string') {
          if (data.method === 'notify_status_update' && Array.isArray(data.params)) this.applyStatus(data.params[0])
          if (['notify_klippy_disconnected', 'notify_klippy_shutdown'].includes(data.method)) this.state.printState = 'unknown'
          for (const listener of this.listeners) listener(data.method)
        }
      } catch { /* Ignore malformed notifications, never replay requests. */ }
    }
    socket.onclose = () => { if (this.socket === socket) this.closeSocket() }
    socket.onerror = () => socket.close()
  }
  private closeSocket(): void {
    const socket = this.socket
    this.socket = null
    if (socket) { socket.onclose = null; socket.close() }
    for (const request of this.pending.values()) { clearTimeout(request.timeout); request.reject(new Error('Moonraker disconnected')) }
    this.pending.clear()
  }
  start(): void {
    if (new URLSearchParams(location.search).get('demo') === '1') {
      this.demo = true
      Object.assign(this.state, { connected: true, hostname: 'VoronBlue2', app: 'Kalico', hostVersion: 'v2026.12.00-3',
        printState: 'standby', lastStateAt: Date.now(), protocol: 2, worker: true })
      return
    }
    this.prefix = apiPrefix(new URLSearchParams(location.search).get('api_prefix') || '')
    try {
      const saved = JSON.parse(sessionStorage.getItem(this.storageKey) || '{}')
      this.token = typeof saved.token === 'string' ? saved.token : ''
      this.refreshToken = typeof saved.refresh === 'string' ? saved.refresh : ''
    } catch { /* Start without stored credentials. */ }
    void this.refresh()
    this.poll = setInterval(() => { void this.refresh() }, 3000)
  }
  stop(): void { if (this.poll) clearInterval(this.poll); this.poll = null; this.closeSocket() }
}

export const connection = new MoonrakerConnection()
