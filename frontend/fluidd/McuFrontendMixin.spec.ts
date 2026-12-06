import { beforeEach, describe, expect, it, vi } from 'vitest'
import Vue from 'vue'
import type {} from '@/plugins/filters'
import type {} from '@/plugins/colorSet'
import type {} from 'vuetify-confirm'
import Adapter from '@/components/settings/mcu-update-manager/McuFrontendMixin'
import Panel from '@/components/settings/mcu-update-manager/McuUpdateManagerPanel.vue'

const mocks = vi.hoisted(() => ({ emit: vi.fn(), agents: vi.fn(), request: vi.fn(), update: vi.fn(), toast: vi.fn() }))
vi.mock('@/api/socketActions', () => ({ SocketActions: {
  serverExtensionsList: mocks.agents, serverExtensionsRequest: mocks.request, machineUpdateStatus: mocks.update
} }))
vi.mock('@/eventBus', () => ({ EventBus: { $emit: mocks.toast } }))

describe('Fluidd MCU adapter', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    Vue.$socket = { emit: mocks.emit } as unknown as typeof Vue.$socket
  })

  it('uses the active authenticated socket and maps nested profile routes', async () => {
    const vm = new Adapter()
    mocks.emit.mockResolvedValue({ choices: ['PD0/PD1'] })
    const result = await vm.mcuFetch('/machine/mcu-update-manager/profile/options?processor=stm32h723')
    expect(mocks.emit).toHaveBeenCalledWith('machine.mcu-update-manager.profile.options', {
      params: { processor: 'stm32h723' }, suppressError: true
    })
    expect(await result.json()).toEqual({ result: { choices: ['PD0/PD1'] } })
    vm.$destroy()
  })

  it('preserves server confirmation tokens and protocol parameters', async () => {
    const vm = new Adapter()
    mocks.emit.mockResolvedValue({ status: 'queued' })
    await vm.mcuFetch('/machine/mcu-update-manager/dfu_flash', { method: 'POST', body: JSON.stringify({
      protocol_version: 2, confirmation_token: 'server-bound-token', device_id: 'dfu-1'
    }) })
    expect(mocks.emit.mock.calls[0][1].params).toEqual({
      protocol_version: 2, confirmation_token: 'server-bound-token', device_id: 'dfu-1'
    })
    vm.$destroy()
  })

  it.each([[-32601, 404], [409, 409], [500, 500]])('preserves backend error %s', async (code, status) => {
    const vm = new Adapter()
    mocks.emit.mockRejectedValue({ code, message: 'Safety check failed' })
    const response = await vm.mcuFetch('/machine/mcu-update-manager/status')
    expect(response.status).toBe(status)
    expect(await response.json()).toEqual({ error: { message: 'Safety check failed' } })
    vm.$destroy()
  })

  it('rejects unknown endpoints and non-object bodies without calling Moonraker', async () => {
    const vm = new Adapter()
    await expect(vm.mcuFetch('/machine/shutdown')).rejects.toThrow('Unsupported')
    await expect(vm.mcuFetch('/machine/mcu-update-manager/flash', { body: '[]' })).rejects.toThrow('Invalid')
    expect(mocks.emit).not.toHaveBeenCalled()
    vm.$destroy()
  })

  it('uses native version refresh and renders notifications as text', async () => {
    const vm = new Adapter()
    await vm.mcuRefreshSoftwareVersions()
    expect(mocks.update).toHaveBeenCalledWith(true)
    vm.mcuToast('info', '&lt;img src=x&gt;')
    expect(mocks.toast).toHaveBeenCalledWith('<img src=x>', { type: 'primary', timeout: 5000 })
    vm.$destroy()
  })

  it('blocks actions on disconnected, printing and paused connections', () => {
    const computed = (Adapter as unknown as { options: { computed: { printerIsPrinting: { get: (this: unknown) => boolean } } } }).options.computed.printerIsPrinting.get
    expect(computed.call({ socketReady: false })).toBe(true)
    expect(computed.call({ socketReady: true, printerBusy: true })).toBe(true)
    expect(computed.call({ socketReady: true, printerPaused: true })).toBe(true)
    expect(computed.call({ socketReady: true, printerBusy: false, printerPaused: false, $typedGetters: { 'firmware/isBusy': true } })).toBe(true)
    expect(computed.call({ socketReady: true, printerBusy: false, printerPaused: false, $typedGetters: { 'firmware/isBusy': false } })).toBe(false)
  })

  it('does not send a mutation to a mismatched backend', async () => {
    const vm = new Panel()
    mocks.emit.mockResolvedValue({ api_version: 1 })
    await expect(vm.fetchApi('/machine/mcu-update-manager/flash', { method: 'POST', body: '{}' })).rejects.toThrow('matching')
    expect(mocks.emit).toHaveBeenCalledTimes(1)
    expect(mocks.emit.mock.calls[0][0]).toBe('machine.mcu-update-manager.protocol')
    vm.$destroy()
  })

  it('submits the server-bound plan only after confirmation', async () => {
    const vm = new Panel()
    mocks.emit.mockResolvedValueOnce({ api_version: 2 })
      .mockResolvedValueOnce({ status: 'confirmation_required', confirmation_token: 'bound-token', summary: 'Board mcu, image abc' })
      .mockResolvedValueOnce({ api_version: 2 })
      .mockResolvedValueOnce({ status: 'queued' })
    const confirm = vi.spyOn(vm, 'confirmAction').mockResolvedValue(true)
    await vm.fetchApi('/machine/mcu-update-manager/flash', { method: 'POST', body: JSON.stringify({ device_id: 'mcu' }) })
    expect(confirm).toHaveBeenCalledWith('Board mcu, image abc')
    expect(mocks.emit.mock.calls[3][1].params).toEqual({ device_id: 'mcu', protocol_version: 2, confirmation_token: 'bound-token' })
    vm.$destroy()
  })
})
