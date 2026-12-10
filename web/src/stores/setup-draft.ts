export interface SetupDraft {
  vendor: string
  profileId: string
  target: string
  stage?: number
  applicationMode?: boolean
  resumeJobId?: string
}
// Persist choices only. Identity, scan results, acknowledgement and plans are live state.
export function setupDraft(value: unknown): SetupDraft | null {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return null
  const record = value as Record<string, unknown>
  const fields = ['vendor', 'profileId', 'target'] as const
  if (fields.some(key => typeof record[key] !== 'string' || (record[key] as string).length > 256)) return null
  return { vendor: record.vendor as string, profileId: record.profileId as string, target: record.target as string,
    ...(Number.isInteger(record.stage) && Number(record.stage) >= 0 && Number(record.stage) <= 3 ? { stage: Math.min(2, Number(record.stage)) } : {}),
    ...(typeof record.applicationMode === 'boolean' ? { applicationMode: record.applicationMode } : {}),
    ...(typeof record.resumeJobId === 'string' && /^[a-f0-9]{32}$/i.test(record.resumeJobId) ? { resumeJobId: record.resumeJobId } : {}) }
}
