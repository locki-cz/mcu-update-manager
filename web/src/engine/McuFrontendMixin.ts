import { Component, Vue } from 'vue-property-decorator'
import { connection } from '../connection'

@Component
export default class McuFrontendMixin extends Vue {
  get nativeFirmwareUpdates(): boolean { return false }
  get printerIsPrinting(): boolean { return connection.blocked }
  mcuFetch(path: string, init?: RequestInit): Promise<Response> { return connection.fetch(path, init) }
  mcuListAgents(): Promise<{ agents: Array<{ name: string }> }> { return connection.json('/server/extensions/list') }
  mcuAgentRequest(params: { agent: string; method: string; arguments: Record<string, unknown> | null }): Promise<unknown> {
    return connection.json('/server/extensions/request', { method: 'POST', body: JSON.stringify(params) })
  }
  async mcuRefreshSoftwareVersions(): Promise<void> { await connection.json('/machine/update/status?refresh=true') }
  mcuToast(kind: 'success' | 'info', text: string): void {
    connection.state.notice = text.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, '&')
    connection.state.noticeKind = kind
  }
}
