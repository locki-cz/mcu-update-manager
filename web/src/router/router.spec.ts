import { describe, expect, it } from 'vitest'
import { devicePath, parseRoute } from './index'

describe('hash routing', () => {
  it('accepts old section links and new deep links without interpreting them as commands', () => {
    expect(parseRoute('#devices').page).toBe('devices')
    expect(parseRoute('')).toEqual({ page: 'overview', path: 'overview' })
    expect(parseRoute('#/devices/ebb/hardware')).toEqual({ page: 'device', id: 'ebb', tab: 'hardware', path: 'devices/ebb/hardware' })
    expect(parseRoute('#/activity/job-123').id).toBe('job-123')
    expect(parseRoute('#/review/update').review).toBe('update')
    expect(parseRoute(devicePath('mcu special')).id).toBe('mcu special')
  })
  it('rejects malformed or ambiguous targets and unknown pages', () => {
    for (const hash of ['#/devices/%ZZ', '#/devices/a%2Fb', '#/devices/a/flash', '#/review/execute', '#/devices/a/overview/more', '#//devices'])
      expect(parseRoute(hash).page).toBe('not-found')
  })
})
