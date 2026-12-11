import { afterEach, describe, expect, it, vi } from 'vitest'
import FirmwareController from './services/FirmwareController'

const engines: InstanceType<typeof FirmwareController>[] = []
afterEach(() => engines.splice(0).forEach(engine => engine.$destroy()))
function engine() {
  const core = new FirmwareController()
  engines.push(core)
  Object.defineProperty(core, 'printerIsPrinting', { get: () => false })
  return core
}

describe('manual discovery progress', () => {
  it('waits for a background refresh, then performs a full discovery exactly once', async () => {
    const core = engine()
    let finishBackground!: () => void
    let finishScan!: () => void
    core.refreshPromise = new Promise<void>(resolve => { finishBackground = resolve })
    core.refresh = vi.fn(() => new Promise<void>(resolve => { finishScan = resolve }))
    const scan = core.scanDevices()
    expect(core.scanning).toBe(true)
    expect(core.refresh).not.toHaveBeenCalled()
    await core.scanDevices()
    finishBackground()
    await Promise.resolve()
    expect(core.refresh).toHaveBeenCalledExactlyOnceWith(true)
    expect(core.scanning).toBe(true)
    finishScan()
    await scan
    expect(core.scanning).toBe(false)
  })
  it('always clears progress after failure and never scans during a write', async () => {
    const core = engine()
    core.refresh = vi.fn(async () => { throw new Error('Disconnected') })
    await expect(core.scanDevices()).rejects.toThrow('Disconnected')
    expect(core.scanning).toBe(false)
    core.busy = true
    await core.scanDevices()
    expect(core.refresh).toHaveBeenCalledTimes(1)
  })
})
