import { isRecord } from '../utils/firmware'
import type { McuUpdateManagerCachedJob } from '../types/firmware'

export function verifiedKatapultResult(job: McuUpdateManagerCachedJob | null | undefined, expected: { jobId: string; profileId: string; target: string }): boolean {
  if (!expected.jobId || job?.job_id !== expected.jobId || job.action !== 'dfu_flash' || job.status !== 'ok') return false
  const result = job.result
  if (!isRecord(result) || result.status !== 'ok' || !isRecord(result.profile) || !isRecord(result.target)) return false
  return result.profile.id === expected.profileId && result.target.firmware_kind === 'katapult' &&
    `katapult:${String(result.target.communication)}` === expected.target
}
