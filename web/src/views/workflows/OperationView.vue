<template>
<section><div data-workflow-body>
                <dl v-if="core.latestJob?.job_id && core.latestJob.job_id === core.operationJobId" class="details"><dt>Operation ID</dt><dd>{{ core.latestJob.job_id }}</dd><dt>Action</dt><dd>{{ core.latestJob.action || 'Unknown' }}</dd><dt>Started</dt><dd>{{ core.latestJob.started_at || 'Not recorded' }}</dd><dt>Status</dt><dd>{{ core.latestJob.status || 'Unknown' }}</dd></dl>
                <div class="mb-2">{{ core.operationDevice }} · {{ core.operationPhase }}</div>
                <p v-if="core.operationKind === 'aldis' && core.aldisRunId">Aldis run: {{ core.aldisRunId }}</p>
                <v-progress-linear v-if="core.operationRunning" indeterminate color="primary" class="mb-3" />
                <v-alert v-if="core.operationError" dense text type="error">{{ core.operationError }}</v-alert>
                <v-alert v-if="core.operationWarning" dense text type="warning">{{ core.operationWarning }}</v-alert>
                <v-alert v-if="core.operationRecoveryRequired" dense text type="warning">The previous operation was interrupted. Inspect the log and recover this device before acknowledging recovery. Acknowledgement does not retry the flash.</v-alert>
                <ol v-if="core.operationSteps.length" class="operation-steps"><li v-for="(step, index) in core.operationSteps" :key="step.id || index"><strong>{{ step.label || step.id }}</strong> · {{ step.status || 'Not reported' }}</li></ol>
                <section v-if="core.operationResults.length"><h3>Device results</h3><dl class="details"><template v-for="(result, index) in core.operationResults"><dt :key="index + '-name'">{{ result.name }}</dt><dd :key="index + '-result'">{{ result.status }}<p v-if="result.message">{{ result.message }}</p></dd></template></dl></section>
                <pre ref="operationLog" class="mcu-update-manager-log-tail" style="white-space: pre-wrap; overflow: auto; max-height: 48vh" @scroll="core.onOperationLogScroll">{{ core.operationText || 'Waiting for output...' }}</pre>
            </div>
<v-divider />
<footer data-workflow-actions><v-spacer /><v-btn v-if="core.operationRecoveryRequired" color="warning" text @click="core.acknowledgeRecovery">Acknowledge recovery</v-btn><v-btn v-if="core.wizardKatapultFlashed && core.operationJobId === core.wizardKatapultJobId && !core.operationRunning" color="primary" text @click="core.continueWizardAfterKatapult">Continue setup</v-btn><v-btn text @click="core.operationOpen = false">{{ core.operationRunning ? 'Hide' : 'Close' }}</v-btn></footer></section>
</template>
<script lang="ts">
import { Component, Prop, Vue, Watch } from 'vue-property-decorator'
import FirmwareController from '../../services/FirmwareController'
@Component
export default class OperationView extends Vue {
  @Prop({ required: true }) readonly core!: InstanceType<typeof FirmwareController>
  mounted() { this.follow() }
  @Watch('core.operationText') follow() {
    this.$nextTick(() => { const log = this.$refs.operationLog as HTMLElement | undefined; if (log && this.core.operationLogFollow) log.scrollTop = log.scrollHeight })
  }
}
</script>
