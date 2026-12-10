import { Component, Vue } from 'vue-property-decorator'
import type { McuUpdateManagerCachedJob, McuUpdateManagerOperation } from '../types/firmware'

@Component
export default class OperationState extends Vue {
  operationOpen = false
  latestJob: McuUpdateManagerCachedJob | null = null
  latestOperation: McuUpdateManagerOperation | null = null
  restoringOperation = false
  operationRunning = false
  operationDevice = ''
  operationPhase = ''
  operationError = ''
  operationWarning = ''
  operationBuildLog = ''
  operationFlashLog = ''
  operationKind = ''
  operationJobId = ''
  operationRecoveryRequired = false
  recoveryJobId = ''
  operationLogFollow = true
  aldisRunMessages: string[] = []
  aldisRunResult: Record<string, unknown> | null = null
  aldisRunId = ''
  get activeOperationId(): string { return this.operationKind === 'aldis' ? (this.aldisRunId ? 'aldis-run-' + this.aldisRunId : 'current') : this.operationJobId || 'current' }
  get operationResults(): Array<{ name: string; status: string; message: string }> {
    const result = this.operationKind === 'aldis' ? this.aldisRunResult : this.latestJob?.job_id === this.operationJobId ? this.latestJob.result : null
    const rows = result?.mcus
    if (!Array.isArray(rows)) return []
    return rows.filter(row => row && typeof row === 'object' && typeof row.name === 'string').map(row => ({ name: row.name as string, status: typeof row.outcome === 'string' ? row.outcome : typeof row.status === 'string' ? row.status : 'Not reported', message: typeof row.message === 'string' ? row.message : '' }))
  }
  get operationSteps() {
    const job = this.latestJob
    const operation = this.latestOperation
    if (this.operationKind === 'aldis' || job?.job_id !== this.operationJobId || !job?.started_at || !operation?.started_at || !(Date.parse(operation.started_at) >= Date.parse(job.started_at))) return []
    return operation.steps || []
  }
  get operationText(): string {
    if (this.operationKind === 'aldis') return this.aldisRunMessages.join('\n')
    return [this.operationBuildLog && `Build log:\n${this.operationBuildLog}`, this.operationFlashLog && `Flash log:\n${this.operationFlashLog}`].filter(Boolean).join('\n\n')
  }
}
