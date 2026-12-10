<template>
<section v-if="workspace.view === 'history'" class="history-view">
          <div class="history-toolbar"><v-select v-model="workspace.historyDevice" :items="workspace.deviceFilters" label="Device" outlined dense hide-details /><v-select v-model="workspace.historyResult" :items="[{ text: 'All results', value: '' }, { text: 'Successful', value: 'ok' }, { text: 'Failed / interrupted', value: 'failed' }]" label="Result" outlined dense hide-details /><v-text-field v-model="workspace.historySearch" label="Search history" :prepend-inner-icon="workspace.icons.search" outlined dense hide-details clearable /></div>
          <v-alert v-if="workspace.historyError" dense text type="warning">{{ workspace.historyError }}</v-alert>
          <div class="split-view"><div class="timeline">
            <div v-if="!workspace.filteredEvents.length" class="empty-state"><v-icon size="36">{{ workspace.icons.history }}</v-icon><h2>{{ workspace.historyLoading ? 'Loading history' : 'No recorded events' }}</h2><p>{{ workspace.historyScope || 'History starts when an operation is recorded or observed.' }}</p></div>
            <template v-for="(event, index) in workspace.filteredEvents"><h3 v-if="index === 0 || workspace.day(workspace.eventTime(event)) !== workspace.day(workspace.eventTime(workspace.filteredEvents[index - 1]))" :key="event.id + '-day'" class="timeline-day">{{ workspace.day(workspace.eventTime(event)) }}</h3>
              <button :key="event.id" class="timeline-event" :class="{ selected: workspace.selectedEvent?.id === event.id }" @click="workspace.selectedEventId = event.id"><time>{{ workspace.time(workspace.eventTime(event)) }}</time><span class="timeline-node"><v-icon size="19" :color="event.status === 'ok' ? 'success' : 'warning'">{{ event.status === 'ok' ? workspace.icons.check : workspace.icons.warning }}</v-icon></span><div class="event-content"><strong>{{ workspace.eventTitle(event) }}</strong><span>{{ event.source === 'aldis' ? 'Aldis' : 'MCU Manager' }} · {{ event.status }}</span><div v-if="event.devices?.length" class="event-devices"><div v-for="device in event.devices" :key="device.name"><b>{{ device.name }}</b><span>{{ workspace.transition(device.before_version, device.target_version) }}</span></div></div><small v-else-if="event.before_version || event.target_ref">{{ workspace.transition(event.before_version, event.target_ref) }}</small><small v-if="event.error" class="warning-text">{{ event.error }}</small></div><v-icon small>{{ workspace.icons.chevron }}</v-icon></button>
            </template><p v-if="workspace.filteredEvents.length" class="history-scope muted">{{ workspace.historyScope }}</p>
          </div>
          <aside v-if="workspace.selectedEvent" class="inspector history-inspector"><h2>{{ workspace.eventTitle(workspace.selectedEvent) }}</h2><p>{{ workspace.dateTime(workspace.eventTime(workspace.selectedEvent)) }}</p><dl class="details"><dt>Source</dt><dd>{{ workspace.selectedEvent.source }}</dd><dt>Result</dt><dd :class="workspace.selectedEvent.status === 'ok' ? 'good' : 'warning-text'">{{ workspace.selectedEvent.status }}</dd><dt>Before</dt><dd>{{ workspace.selectedEvent.before_version || 'Not recorded' }}</dd><dt>Target / ref</dt><dd>{{ workspace.selectedEvent.target_ref || 'See device results' }}</dd><dt>Completed</dt><dd>{{ workspace.selectedEvent.completed_at ? workspace.dateTime(workspace.selectedEvent.completed_at) : 'Time not recorded' }}</dd><dt v-if="workspace.selectedEvent.profile_id">Profile</dt><dd v-if="workspace.selectedEvent.profile_id">{{ workspace.selectedEvent.profile_id }}</dd></dl>
            <div v-if="workspace.selectedEvent.devices?.length" class="inspector-section"><h3>Device results</h3><div v-for="device in workspace.selectedEvent.devices" :key="device.name" class="event-device-result"><strong>{{ device.name }}</strong><span>{{ workspace.transition(device.before_version, device.target_version) }}</span><small>{{ device.status }} {{ device.message }}</small></div></div>
            <v-btn v-if="workspace.eventDevice(workspace.selectedEvent)" outlined color="primary" class="mt-5" @click="workspace.openVersions(workspace.eventDevice(workspace.selectedEvent))"><v-icon small left>{{ workspace.icons.rollback }}</v-icon>Review available versions</v-btn>
            <v-btn v-if="workspace.selectedEvent.messages?.length" text small color="primary" class="mt-3" @click="workspace.historyLog(workspace.selectedEvent)"><v-icon small left>{{ workspace.icons.log }}</v-icon>View recorded output</v-btn>
          </aside></div>
        </section>
</template>
<script lang="ts">
import { Component, Prop, Vue } from 'vue-property-decorator'
import WorkspaceStore from '../stores/WorkspaceStore'
import CartographerControls from '../CartographerControls.vue'
@Component({ components: { CartographerControls } })
export default class HistoryView extends Vue {
  @Prop({ required: true }) readonly workspace!: InstanceType<typeof WorkspaceStore>
}
</script>
