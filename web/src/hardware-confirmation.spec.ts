import { afterEach, describe, expect, it } from 'vitest'
import McuEngine from './services/FirmwareController'

const engines: InstanceType<typeof McuEngine>[] = []
afterEach(() => engines.splice(0).forEach(engine => engine.$destroy()))

describe('Cartographer hardware identity', () => {
  function setup(transport: string) {
    const engine = new McuEngine()
    engines.push(engine)
    const profile = (id: string, mode: string) => ({ id, name: id, chips: ['stm32g431xx'], transports: [mode],
      verification: { ready: false, reasons: ['Not a local Klipper build'] },
      settings: { update_method: 'cartographer_prebuilt_bin' } })
    engine.status = { profile_catalog: [profile('cartographer_can', 'can'), profile('cartographer_usb', 'usb'),
      { id: 'unrelated', verification: { ready: true, reasons: [] } } ] }
    const device = { id: 'probe', transport, detected_chip: 'stm32g431xx', vendor_firmware: { manager: 'cartographer' },
      likely_profiles: [{ id: `cartographer_${transport}`, name: 'Cartographer', score: 90 }] }
    return { engine, device }
  }
  for (const transport of ['can', 'usb']) {
    it(`allows explicit ${transport} identity confirmation without Klipper build settings`, () => {
      const { engine, device } = setup(transport)
      expect(engine.hardwareProfileOptions(device).map(option => option.value)).toEqual([`cartographer_${transport}`])
      expect(engine.selectedHardwareProfile(device)).toBe(`cartographer_${transport}`)
      expect(engine.canConfirmHardwareProfile(device)).toBe(false)
      engine.setCartographerRevision(device, 'v4.1')
      expect(engine.canConfirmHardwareProfile(device)).toBe(true)
      expect(engine.hardwareProfileOptions(device)[0].label).not.toContain('needs build settings')
      engine.setSelectedHardwareProfile(device, 'unrelated')
      expect(engine.canConfirmHardwareProfile(device)).toBe(false)
    })
  }
  it('does not offer vendor profiles to a generic Klipper device or accept the wrong transport', () => {
    const { engine, device } = setup('can')
    engine.setSelectedHardwareProfile(device, 'cartographer_usb')
    expect(engine.canConfirmHardwareProfile(device)).toBe(false)
    expect(engine.hardwareProfileOptions({ ...device, vendor_firmware: undefined }).map(option => option.value)).toEqual(['unrelated'])
  })
  it('keeps every physical revision distinct and rejects an unknown selection', () => {
    const { engine, device } = setup('can')
    for (const revision of ['v2', 'v3', 'v4.0', 'v4.1', 'v4.2']) {
      engine.setCartographerRevision(device, revision)
      expect(engine.cartographerRevision(device)).toBe(revision)
      expect(engine.canConfirmHardwareProfile(device)).toBe(true)
    }
    engine.setCartographerRevision(device, 'v5')
    expect(engine.canConfirmHardwareProfile(device)).toBe(false)
    expect(engine.cartographerRevision({ ...device, id: 'another-probe' })).toBe('')
  })
})
