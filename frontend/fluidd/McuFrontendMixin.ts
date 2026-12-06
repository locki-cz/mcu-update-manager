import { Component, Mixins } from 'vue-property-decorator'
import Vue from 'vue'
import StateMixin from '@/mixins/state'
import { SocketActions } from '@/api/socketActions'
import { EventBus } from '@/eventBus'
import { isRecord } from './mcu-helpers'

const endpoints = ['protocol', 'status', 'operation', 'log', 'confirm', 'profile', 'profile.options', 'profile.save',
  'compare_firmware_ref', 'switch_firmware_ref', 'build', 'update_legacy', 'flash', 'verify',
  'cartographer_flash', 'cartographer_usb_to_can', 'cartographer_dfu_flash', 'dfu_flash', 'acknowledge_recovery'] as const
type McuMethod = `machine.mcu-update-manager.${typeof endpoints[number]}`
type McuMethods = { [K in McuMethod]: { params: Record<string, unknown>; result: unknown } }
declare global { namespace Moonraker { interface Methods extends McuMethods {} } }

@Component
export default class McuFrontendMixin extends Mixins(StateMixin) {
  get printerIsPrinting(): boolean {
    return !this.socketReady || this.printerBusy || this.printerPaused || this.$typedGetters['firmware/isBusy']
  }
  get nativeFirmwareUpdates(): boolean { return this.$typedGetters['firmware/isAvailable'] }

  mcuToast(kind: 'success' | 'info', message: string): void {
    // Fluidd renders messages as text, while the shared panel escapes HTML for Mainsail.
    const text = message.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, '&')
    EventBus.$emit(text, { type: kind === 'info' ? 'primary' : kind, timeout: 5000 })
  }

  mcuListAgents() { return SocketActions.serverExtensionsList({ suppressError: true }) }
  mcuAgentRequest(params: { agent: string; method: string; arguments: Record<string, unknown> | null }): Promise<unknown> {
    return SocketActions.serverExtensionsRequest(params, { suppressError: true })
  }
  async mcuRefreshSoftwareVersions(): Promise<void> { await SocketActions.machineUpdateStatus(true) }

  async mcuFetch(path: string, init?: RequestInit): Promise<Response> {
    const url = new URL(path, 'http://mcu.invalid')
    const prefix = '/machine/mcu-update-manager/'
    const endpoint = url.pathname.slice(prefix.length).replace(/\//g, '.')
    if (!url.pathname.startsWith(prefix) || !endpoints.some(value => value === endpoint)) throw new Error('Unsupported MCU endpoint')
    const params: Record<string, unknown> = Object.fromEntries(url.searchParams)
    if (init?.body) {
      const body: unknown = JSON.parse(String(init.body))
      if (!isRecord(body)) throw new Error('Invalid MCU request body')
      Object.assign(params, body)
    }
    try {
      // Use Fluidd's already authenticated, currently selected printer connection.
      const result = await Vue.$socket.emit(`machine.mcu-update-manager.${endpoint}` as McuMethod, { params, suppressError: true })
      return new Response(JSON.stringify({ result }), { status: 200 })
    } catch (error) {
      const code = isRecord(error) ? Number(error.code) : 0
      const status = code >= 400 && code <= 599 ? code : code === -32601 ? 404 : 500
      const message = error instanceof Error ? error.message : isRecord(error) && typeof error.message === 'string' ? error.message : 'MCU request failed'
      return new Response(JSON.stringify({ error: { message } }), { status })
    }
  }
}
