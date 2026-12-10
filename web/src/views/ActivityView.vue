<template>
  <section>
    <operation-view v-if="current" :core="workspace.core" />
    <template v-else-if="event"><h2>{{ workspace.eventTitle(event) }}</h2><dl class="details"><dt>Operation ID</dt><dd>{{ event.id }}</dd><dt>Source</dt><dd>{{ event.source }}</dd><dt>Status</dt><dd>{{ event.status }}</dd><dt>Started</dt><dd>{{ workspace.dateTime(event.started_at) }}</dd><dt>Completed</dt><dd>{{ workspace.dateTime(event.completed_at) }}</dd></dl><v-alert v-if="event.error" dense text type="error">{{ event.error }}</v-alert><section v-if="event.devices?.length"><h3>Device results</h3><dl class="details"><template v-for="(device, index) in event.devices"><dt :key="index + '-name'">{{ device.name }}</dt><dd :key="index + '-result'">{{ device.status }}<p>{{ workspace.transition(device.before_version, device.target_version) }}</p><p v-if="device.message">{{ device.message }}</p></dd></template></dl></section><pre class="connection-snippet">{{ (event.messages || []).map(item => (item.device ? item.device + ': ' : '') + item.message).join('\n') || 'No retained log output is available.' }}</pre></template>
    <v-alert v-else dense text type="info">{{ workspace.route.id ? 'This operation is not available in the retained activity. No action has been replayed.' : 'No operation is in progress.' }}</v-alert>
    <a href="#/history">Operation history</a>
  </section>
</template>
<script lang="ts">
import { Component, Prop, Vue } from 'vue-property-decorator'
import WorkspaceStore from '../stores/WorkspaceStore'
import OperationView from './workflows/OperationView.vue'
@Component({ components: { OperationView } })
export default class ActivityView extends Vue {
  @Prop({ required: true }) readonly workspace!: WorkspaceStore
  get current() { const core = this.workspace.core; return !!core && (core.operationJobId || core.operationRunning || core.operationText || core.operationRecoveryRequired) && (!this.workspace.route.id || this.workspace.route.id === 'current' || this.workspace.route.id === core.activeOperationId) }
  get event() { return this.workspace.events.find(event => event.id === this.workspace.route.id) }
  mounted() { void this.workspace.loadHistory() }
}
</script>
