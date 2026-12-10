import { afterEach, describe, expect, it, vi } from 'vitest'
import FirmwareController from './FirmwareController'
import { verifiedKatapultResult } from './setup-resume'
import { setupDraft } from '../stores/setup-draft'
import type { McuUpdateManagerCachedJob } from '../types/firmware'

const engines: FirmwareController[] = []
afterEach(() => { engines.splice(0).forEach(engine => engine.$destroy()); vi.restoreAllMocks() })
const id = 'a'.repeat(32)
const expected = { jobId: id, profileId: 'board', target: 'katapult:usb' }
const proof: McuUpdateManagerCachedJob = { job_id: id, status: 'ok', action: 'dfu_flash', result: { status: 'ok', profile: { id: 'board' }, target: { firmware_kind: 'katapult', communication: 'usb' } } }
function engine() {
  const core = new FirmwareController(); engines.push(core)
  core.status = { devices: [{ id: 'dfu', transport: 'dfu', usb_device: { vid_pid: '0483:df11' } }], profile_catalog: [{ id: 'board', vendor: 'Vendor', name: 'Board', supports_dfu: true, verification: { ready: true, reasons: [] }, settings: { klipper: { processor: 'STM32H723', architecture: 'stm32' }, katapult: { communication: 'usb' } }, initial_flash: { dfu_vid_pid: '0483:df11' }, targets: [{ kind: 'katapult', communication: 'usb', label: 'Katapult (USB)' }] }] }
  core.wizardProfileId = 'board'; core.wizardVendor = 'Vendor'; core.wizardTarget = 'katapult:usb'
  return core
}
describe('backend-verified setup continuation', () => {
  it('requires exact successful job, profile, kind and transport evidence', () => {
    expect(verifiedKatapultResult(proof, expected)).toBe(true)
    for (const job of [null, { ...proof, job_id: 'other' }, { ...proof, status: 'failed' }, { ...proof, action: 'flash' }, { ...proof, result: null }, { ...proof, result: { status: 'ok', profile: { id: 'other' }, target: { firmware_kind: 'katapult', communication: 'usb' } } }]) expect(verifiedKatapultResult(job, expected)).toBe(false)
    expect(verifiedKatapultResult(proof, { ...expected, target: 'katapult:canbus' })).toBe(false)
  })
  it('restores a reconnect step only from the backend and never restores acknowledgement or scan', async () => {
    const core = engine(); core.wizardResumeJobId = id; core.latestJob = proof
    vi.spyOn(core, 'refreshOperation').mockResolvedValue()
    core.wizardConfirmed = true; core.wizardScanned = true
    await core.restoreWizardResume()
    expect(core.wizardKatapultFlashed).toBe(true); expect(core.wizardStage).toBe(2)
    expect(core.wizardConfirmed).toBe(false); expect(core.wizardScanned).toBe(false)
  })
  it('does not trust a stale or forged browser completion hint', async () => {
    const core = engine(); core.wizardResumeJobId = id; core.latestJob = { ...proof, job_id: 'other' }
    vi.spyOn(core, 'refreshOperation').mockResolvedValue()
    await core.restoreWizardResume()
    expect(core.wizardKatapultFlashed).toBe(false); expect(core.wizardResumeNotice).toContain('cannot be verified')
  })
  it('stages require a selected profile, supported target and fresh discovery', () => {
    const core = engine(); expect(core.wizardCanContinue).toBe(true); core.nextWizardStage(); expect(core.wizardStage).toBe(1)
    core.nextWizardStage(); expect(core.wizardStage).toBe(2); expect(core.wizardCanContinue).toBe(false)
    core.wizardDeviceId = 'dfu'; core.wizardScanned = true; core.nextWizardStage(); expect(core.wizardStage).toBe(3)
    core.wizardConfirmed = true; core.previousWizardStage(); expect(core.wizardConfirmed).toBe(false)
  })
  it('drafts never restore a review stage or device identity', () => {
    expect(setupDraft({ vendor: 'Vendor', profileId: 'board', target: 'katapult:usb', stage: 3, resumeJobId: id, wizardConfirmed: true, wizardDeviceId: 'dfu' })).toEqual({ vendor: 'Vendor', profileId: 'board', target: 'katapult:usb', stage: 2, resumeJobId: id })
  })
})
