import { afterEach, describe, expect, it, vi } from 'vitest'
import FirmwareController from './FirmwareController'
import type { McuUpdateManagerOperationStatus } from '../types/firmware'

const engines: FirmwareController[] = []
afterEach(() => { engines.splice(0).forEach(engine => engine.$destroy()); vi.restoreAllMocks(); vi.unstubAllGlobals() })
function engine(snapshot: McuUpdateManagerOperationStatus) {
  const core = new FirmwareController(); engines.push(core)
  vi.stubGlobal('window', globalThis)
  vi.spyOn(core, 'refresh').mockResolvedValue()
  const api = vi.spyOn(core, 'fetchApi').mockResolvedValue(snapshot)
  return { core, api }
}
const job = { job_id: 'job-1', action: 'flash', device_id: 'ebb', started_at: '2026-12-11T00:00:00Z' }
describe('operation restoration and recovery boundary', () => {
  for (const status of ['queued', 'running', 'ok', 'failed', 'blocked', 'interrupted']) it(`restores ${status} without replaying a firmware command`, async () => {
    const { core, api } = engine({ job: { ...job, status, error: status === 'failed' ? 'Verification failed' : '' }, operation: { started_at: '2026-12-11T00:00:01Z', log_tail: 'Recorded firmware output', steps: [{ id: 'verify', label: 'Verify image', status }] } })
    await core.restoreCachedOperation()
    expect(api.mock.calls.every(([path, init]) => path.endsWith('/operation') && !init)).toBe(true)
    expect(core.operationJobId).toBe('job-1'); expect(core.operationRunning).toBe(['queued', 'running'].includes(status))
    expect(core.operationRecoveryRequired).toBe(status === 'interrupted')
    expect(core.operationText).toContain('Recorded firmware output')
  })
  it('does not associate stale output or verification steps with the current job', async () => {
    const { core } = engine({ job: { ...job, status: 'running' }, operation: { started_at: '2026-12-10T00:00:00Z', log_tail: 'OTHER DEVICE', steps: [{ id: 'verify', status: 'ok' }] } })
    await core.refreshOperation(); expect(core.operationText).not.toContain('OTHER DEVICE'); expect(core.operationSteps).toEqual([])
  })
  it('acknowledgement never retries or flashes and cancelling does not acknowledge', async () => {
    const { core, api } = engine({ job: { ...job, status: 'interrupted' } })
    await core.refreshOperation(); api.mockClear()
    const confirmation = vi.spyOn(core, 'confirmAction').mockResolvedValue(false)
    await core.acknowledgeRecovery(); expect(api).not.toHaveBeenCalled()
    confirmation.mockResolvedValue(true); await core.acknowledgeRecovery()
    expect(api.mock.calls.filter(([, init]) => init?.method === 'POST').map(([path]) => path)).toEqual(['/machine/mcu-update-manager/acknowledge_recovery'])
    expect(JSON.parse(String(api.mock.calls[0][1]?.body))).toEqual({ job_id: 'job-1', device_checked: true })
  })
  it('retains explicit per-device Aldis outcomes without inventing success', () => {
    const { core } = engine({}); core.operationKind = 'aldis'
    core.aldisRunResult = { mcus: [{ name: 'ebb', outcome: 'success' }, { name: 'mcu', outcome: 'failed', message: 'Reconnect failed' }, { name: 'other' }, { outcome: 'success' }] }
    expect(core.operationResults).toEqual([{ name: 'ebb', status: 'success', message: '' }, { name: 'mcu', status: 'failed', message: 'Reconnect failed' }, { name: 'other', status: 'Not reported', message: '' }])
  })
  it('does not replace the current Aldis result with an old terminal manager job', async () => {
    const { core } = engine({ job: { ...job, status: 'failed', error: 'OLD RESULT' } })
    core.operationKind = 'aldis'; core.aldisRunMessages = ['New Aldis result']; core.aldisRunResult = { outcome: 'success' }
    await core.refreshOperation()
    expect(core.operationKind).toBe('aldis'); expect(core.operationText).toBe('New Aldis result'); expect(core.operationError).not.toContain('OLD RESULT')
  })
  it('restores a finished Aldis run when no manager job is retained', async () => {
    const { core } = engine({ job: null }); core.aldisRunId = '123'; core.aldisRunResult = { outcome: 'failed' }
    await core.restoreCachedOperation()
    expect(core.operationKind).toBe('aldis'); expect(core.operationRunning).toBe(false); expect(core.operationError).toContain('Aldis reported a failed update')
  })
})
