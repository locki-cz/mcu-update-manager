import { describe, expect, it, vi } from 'vitest'
import { apiPrefix, MoonrakerConnection } from './connection'

describe('same-origin connection safety', () => {
  it('accepts only local API prefixes', () => {
    expect(apiPrefix('')).toBe('')
    expect(apiPrefix('/printer_2')).toBe('/printer_2')
    for (const prefix of ['https://example.org', '//example.org', '/..', '/api?token=secret', '/a\\b']) {
      expect(() => apiPrefix(prefix)).toThrow()
    }
  })

  it('blocks firmware operations for unknown, stale and active printer state', () => {
    const connection = new MoonrakerConnection()
    expect(connection.blocked).toBe(true)
    Object.assign(connection.state, { connected: true, printState: 'standby', lastStateAt: Date.now() })
    expect(connection.blocked).toBe(false)
    connection.state.printState = 'printing'
    expect(connection.blocked).toBe(true)
    connection.state.printState = 'paused'
    expect(connection.blocked).toBe(true)
    connection.state.printState = 'standby'
    connection.state.lastStateAt = Date.now() - 9000
    expect(connection.blocked).toBe(true)
  })

  it('never sends demo mutations to a real server', async () => {
    const network = vi.spyOn(globalThis, 'fetch')
    const connection = new MoonrakerConnection()
    connection.demo = true
    const result = await connection.fetch('/machine/mcu-update-manager/flash', { method: 'POST' })
    expect(result.status).toBe(403)
    expect((await connection.fetch('/machine/mcu-update-manager/flash', { method: 'DELETE' })).status).toBe(403)
    expect(network).not.toHaveBeenCalled()
    expect(connection.blocked).toBe(true)
    network.mockRestore()
  })

  it('rejects external endpoints before accessing the network', async () => {
    const connection = new MoonrakerConnection()
    await expect(connection.fetch('https://example.org')).rejects.toThrow()
    await expect(connection.fetch('/printer/../access/login')).rejects.toThrow()
  })
})
