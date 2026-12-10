<template>
  <v-app>
    <button class="skip-link" type="button" @click="focusContent">Skip to content</button>
    <div v-if="workspace" class="workspace redesign">
      <aside class="navigation" aria-label="Main navigation">
        <div class="brand"><img class="mcu-icon brand-icon" :src="'./mcu-icon.png'" alt=""><span>MCU Update<br>Manager</span></div>
        <nav><a v-for="item in navigation" :key="item.id" :href="'#/' + item.id" :class="{ active: workspace.view === item.id }">{{ item.label }}</a></nav>
        <a class="back-link" :href="workspace.printerUrl">Back to printer</a>
      </aside>
      <div class="workspace-main">
        <header class="topbar"><strong>{{ workspace.state.hostname || 'Printer' }}</strong><span>{{ workspace.state.connected ? workspace.state.printState : 'Disconnected' }}</span><a v-if="workspace.busy" href="#/activity">Operation in progress</a><span v-if="workspace.connection.demo">Read-only demo</span></header>
        <nav class="mobile-navigation" aria-label="Mobile navigation"><a href="#/devices">Devices</a><a href="#/add-device">Add device</a><a href="#/activity">Activity</a><button type="button" @click="workspace.mobileNav = !workspace.mobileNav">More</button></nav>
        <nav v-if="workspace.mobileNav" class="mobile-more"><a v-for="item in navigation" :key="item.id" :href="'#/' + item.id" @click="workspace.mobileNav = false">{{ item.label }}</a></nav>
        <main ref="content" tabindex="-1">
          <div class="page-heading"><h1>{{ workspace.pageTitle }}</h1><div class="page-tools"><v-btn v-if="workspace.view === 'devices'" small outlined :loading="workspace.core && workspace.core.loading" :disabled="workspace.busy || workspace.blocked" @click="workspace.scan">Scan</v-btn><template v-if="workspace.view === 'history'"><v-btn small outlined :loading="workspace.historyLoading" @click="workspace.loadHistory">Refresh history</v-btn><v-btn small outlined :disabled="!workspace.events.length" @click="workspace.exportHistory">Export</v-btn></template><v-btn v-if="workspace.view === 'profiles' && workspace.core" small outlined color="primary" :disabled="workspace.blocked || workspace.busy" @click="workspace.core.openCustomProfile()">Custom profile</v-btn></div></div>
          <v-alert v-if="workspace.state.error && !workspace.state.needsLogin" dense text type="error">{{ workspace.state.error }}</v-alert>
          <v-alert v-if="workspace.core && workspace.core.errorMessage" dense text type="error">{{ workspace.core.errorMessage }}</v-alert>
          <v-alert v-if="workspace.state.notice" dense text type="info">{{ workspace.state.notice }}</v-alert>
          <v-alert v-if="workspace.writeBlockReason && !workspace.state.needsLogin" dense text type="info">{{ workspace.writeBlockReason }}</v-alert>
          <login-view v-if="workspace.state.needsLogin || workspace.view === 'login'" :workspace="workspace" />
          <template v-else-if="workspace.core">
            <section v-if="workspace.view === 'overview'"><h2>Printer firmware</h2><dl class="details"><dt>Moonraker</dt><dd>{{ workspace.state.connected ? 'Connected' : 'Disconnected' }}</dd><dt>Host</dt><dd>{{ workspace.state.hostVersion || 'Unknown' }}</dd><dt>Devices</dt><dd>{{ workspace.devices.length }}</dd><dt>Updates available</dt><dd>{{ workspace.availableUpdates }}</dd><dt>Hardware review required</dt><dd>{{ workspace.hardwareReviews }}</dd><dt>Worker</dt><dd>{{ workspace.ready ? 'Connected' : 'Not ready' }}</dd></dl><v-alert v-if="workspace.bulkBlockedReason" dense text type="info">{{ workspace.bulkBlockedReason }}</v-alert><a href="#/devices">Review devices and updates</a><p><a href="#/add-device">Add device / resume setup</a></p><p><a href="#/activity">Current operation</a></p><v-alert v-if="workspace.core.operationError" dense text type="error">{{ workspace.core.operationError }} <a href="#/activity">Review operation</a></v-alert></section>
            <devices-view v-else-if="workspace.view === 'devices'" :workspace="workspace" />
            <device-detail-view v-else-if="workspace.view === 'device'" :workspace="workspace" />
            <setup-view v-else-if="workspace.view === 'add-device'" :core="workspace.core" />
            <host-versions v-else-if="workspace.view === 'klipper'" :engine="workspace.core" />
            <activity-view v-else-if="workspace.view === 'activity'" :workspace="workspace" />
            <history-view v-else-if="workspace.view === 'history'" :workspace="workspace" />
            <profiles-view v-else-if="workspace.view === 'profiles'" :workspace="workspace" />
            <profile-editor-view v-else-if="workspace.view === 'profile-editor' && workspace.core.profileEditorOpen" :core="workspace.core" />
            <settings-view v-else-if="workspace.view === 'settings'" :workspace="workspace" />
            <confirmation-view v-else-if="workspace.route.review === 'confirmation' && workspace.core.reviewOpen" :core="workspace.core" />
            <update-review-view v-else-if="workspace.route.review === 'update' && workspace.core.updateReviewOpen" :core="workspace.core" />
            <bulk-review-view v-else-if="workspace.route.review === 'bulk' && workspace.core.bulkReviewOpen" :core="workspace.core" />
            <section v-else><v-alert text type="info">This page or review is unavailable. No action has been started. Return to the device and prepare a new review.</v-alert><a href="#/devices">Devices</a></section>
          </template>
        </main>
      </div>
    </div>
  </v-app>
</template>
<script lang="ts">
import { Component, Vue } from 'vue-property-decorator'
import WorkspaceStore from './stores/WorkspaceStore'
import DevicesView from './views/DevicesView.vue'
import DeviceDetailView from './views/DeviceDetailView.vue'
import HistoryView from './views/HistoryView.vue'
import ProfilesView from './views/ProfilesView.vue'
import SettingsView from './views/SettingsView.vue'
import LoginView from './views/LoginView.vue'
import ActivityView from './views/ActivityView.vue'
import HostVersions from './HostVersions.vue'
import SetupView from './views/workflows/SetupView.vue'
import ConfirmationView from './views/workflows/ConfirmationView.vue'
import UpdateReviewView from './views/workflows/UpdateReviewView.vue'
import BulkReviewView from './views/workflows/BulkReviewView.vue'
import ProfileEditorView from './views/workflows/ProfileEditorView.vue'
@Component({ components: { DevicesView, DeviceDetailView, HistoryView, ProfilesView, SettingsView, LoginView, ActivityView, HostVersions, SetupView, ConfirmationView, UpdateReviewView, BulkReviewView, ProfileEditorView } })
export default class App extends Vue {
  workspace: WorkspaceStore | null = null
  navigation = [{ id: 'overview', label: 'Overview' }, { id: 'devices', label: 'Devices' }, { id: 'add-device', label: 'Add device' }, { id: 'klipper', label: 'Klipper / Kalico' }, { id: 'activity', label: 'Activity' }, { id: 'history', label: 'History' }, { id: 'profiles', label: 'Hardware profiles' }, { id: 'settings', label: 'Settings' }]
  mounted() { this.workspace = new WorkspaceStore({ parent: this }); this.workspace.start() }
  beforeDestroy() { this.workspace?.$destroy() }
  focusContent() { (this.$refs.content as HTMLElement | undefined)?.focus() }
}
</script>
