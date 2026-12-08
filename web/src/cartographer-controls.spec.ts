import { afterEach, describe, expect, it, vi } from 'vitest'
import CartographerControls from './CartographerControls.vue'
import McuEngine from './generated/McuUpdateManagerPanel.vue'
import { connection } from './connection'

const instances: Array<{ $destroy(): void }> = []
const protocol = connection.state.protocol
const worker = connection.state.worker
afterEach(() => {
  instances.splice(0).forEach(instance => instance.$destroy())
  vi.restoreAllMocks()
  connection.state.protocol = protocol
  connection.state.worker = worker
})

describe('Cartographer control safety', () => {
  function setup() {
    const engine = new McuEngine()
    const device = { id: 'probe', transport: 'can', vendor_firmware: { manager: 'cartographer',
      selected: { version: '6.3.0' }, available_versions: [{ version: '6.3.0', firmware: { full: {} } }] } }
    const controls = new CartographerControls({ propsData: { engine, device } })
    instances.push(controls, engine)
    const blocked = vi.spyOn(connection, 'blocked', 'get').mockReturnValue(false)
    connection.state.protocol = 2
    connection.state.worker = true
    return { controls, engine, blocked }
  }
  it('uses the same selected full/lite version as the shared flash engine', () => {
    const { controls, engine } = setup()
    expect(controls.selectedKey).toBe('6.3.0:full')
    engine.setCartographerFirmwareKey(controls.device, '6.2.0:lite')
    expect(controls.selectedKey).toBe('6.2.0:lite')
    expect(engine.selectedCartographerFlavour(controls.device)).toBe('lite')
    expect(engine.selectedCartographerVersion(controls.device)).toBe('6.2.0')
  })
  it('requires backend readiness, idle state and a compatible worker', () => {
    const { controls, engine, blocked } = setup()
    expect(controls.disabled(undefined)).toBe(true)
    expect(controls.disabled(true)).toBe(false)
    blocked.mockReturnValue(true)
    expect(controls.disabled(true)).toBe(true)
    blocked.mockReturnValue(false)
    engine.busy = true
    expect(controls.disabled(true)).toBe(true)
    engine.busy = false
    engine.aldisRunning = true
    expect(controls.disabled(true)).toBe(true)
    engine.aldisRunning = false
    connection.state.worker = false
    expect(controls.disabled(true)).toBe(true)
    connection.state.worker = true
    connection.state.protocol = 1
    expect(controls.disabled(true)).toBe(true)
  })
})
