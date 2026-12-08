import { afterEach, describe, expect, it, vi } from 'vitest'
import McuEngine from './generated/McuUpdateManagerPanel.vue'

const engines: InstanceType<typeof McuEngine>[] = []
afterEach(() => { engines.splice(0).forEach(engine => engine.$destroy()); vi.restoreAllMocks() })

describe('one server-bound legacy update review', () => {
  function setup() {
    const engine = new McuEngine()
    engines.push(engine)
    vi.spyOn(engine, 'printerIsPrinting', 'get').mockReturnValue(false)
    const device = { id: 'ebb', confirmed_profile: 'board', confirmed_by_user: true,
      actions: { can_build: true, can_flash: true } }
    engine.status = { devices: [device], profile_catalog: [{ id: 'board', name: 'Board',
      verification: { ready: true, reasons: [] }, settings: { klipper: { processor: 'STM32G0B1' } } }] }
    engine.aldisHostVersion = 'v1-2'
    vi.spyOn(engine, 'aldisDevice').mockReturnValue({ name: 'ebb', state: 'unsupported_legacy' })
    const requests: Record<string, unknown>[] = []
    const transport = vi.spyOn(engine, 'mcuFetch').mockImplementation(async (path, init) => {
      if (path.endsWith('/protocol')) return new Response(JSON.stringify({ result: { api_version: 2 } }))
      const body = JSON.parse(String(init?.body))
      requests.push(body)
      return new Response(JSON.stringify({ result: body.confirmation_token ? { status: 'queued', job_id: 'job' } :
        { status: 'confirmation_required', confirmation_token: 'one-use', source_commit: 'a'.repeat(40), summary: 'Server plan' } }))
    })
    const prompt = vi.spyOn(engine, 'confirmAction').mockResolvedValue(false)
    vi.spyOn(engine, 'openOperationDialog').mockImplementation(() => {})
    vi.spyOn(engine, 'startProgressRefresh').mockImplementation(() => {})
    vi.spyOn(engine, 'refreshOperation').mockResolvedValue()
    vi.spyOn(engine, 'refresh').mockResolvedValue()
    return { engine, device, requests, prompt, transport }
  }
  it('previews without writing, then submits exactly the reviewed single-use token', async () => {
    const { engine, device, requests, prompt } = setup()
    await engine.updateLegacy(device)
    expect(engine.singleUpdateDialog).toBe(true)
    expect(engine.singleUpdateSourceCommit).toBe('a'.repeat(40))
    expect(requests).toHaveLength(1)
    expect(requests[0].confirmation_token).toBeUndefined()
    await engine.confirmSingleUpdate()
    expect(requests).toHaveLength(1)
    engine.singleUpdateConfirmed = true
    await engine.confirmSingleUpdate()
    expect(requests).toHaveLength(2)
    expect(requests[1]).toEqual({ device_id: 'ebb', firmware_ref: 'current', protocol_version: 2, confirmation_token: 'one-use' })
    expect(engine.singleUpdatePlanToken).toBe('')
    expect(prompt).not.toHaveBeenCalled()
  })
  it('does not execute after cancellation or an eligibility/target change', async () => {
    const { engine, device, requests } = setup()
    await engine.updateLegacy(device)
    engine.singleUpdateDialog = false
    engine.singleUpdateConfirmed = true
    await engine.confirmSingleUpdate()
    expect(requests).toHaveLength(1)
    await engine.updateLegacy(device)
    engine.singleUpdateConfirmed = true
    engine.aldisHostVersion = 'v1-3'
    await engine.confirmSingleUpdate()
    expect(requests).toHaveLength(2)
    expect(engine.errorMessage).toContain('changed')
  })
  it('never retries automatically when the server rejects an expired/changed token', async () => {
    const { engine, device, requests, prompt, transport } = setup()
    await engine.updateLegacy(device)
    transport.mockImplementation(async (path) => new Response(JSON.stringify(path.endsWith('/protocol') ?
      { result: { api_version: 2 } } : { error: { message: 'The flash plan expired or changed.' } }),
      { status: path.endsWith('/protocol') ? 200 : 400 }))
    engine.singleUpdateConfirmed = true
    await engine.confirmSingleUpdate()
    expect(engine.errorMessage).toContain('expired or changed')
    expect(engine.singleUpdatePlanToken).toBe('')
    expect(requests).toHaveLength(1)
    expect(prompt).not.toHaveBeenCalled()
  })
})
