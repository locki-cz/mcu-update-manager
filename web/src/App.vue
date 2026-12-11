<template>
  <v-app>
    <button class="skip-link" type="button" @click="focusContent">Skip to content</button>
    <div v-if="workspace" class="workspace redesign">
      <aside class="navigation" aria-label="Main navigation">
        <div class="brand"><img class="mcu-icon brand-icon" :src="'./mcu-icon.png'" alt=""><span>MCU Update<br>Manager</span></div>
        <nav><a v-for="item in navigation" :key="item.id" :href="'#/' + item.id" :class="{ active: workspace.view === item.id || (item.id === 'devices' && workspace.view === 'add-device') }">{{ item.label }}</a></nav>
        <a class="back-link" :href="workspace.printerUrl">Back to printer</a>
      </aside>
      <div class="workspace-main">
        <header class="topbar"><strong>{{ workspace.state.hostname || 'Printer' }}</strong><span>{{ workspace.state.connected ? workspace.state.printState : 'Disconnected' }}</span><a v-if="workspace.busy" href="#/activity">Operation in progress</a><span v-if="workspace.connection.demo">Read-only demo</span><div class="topbar-tools"><v-btn icon aria-label="Toggle dark theme" :title="$vuetify.theme.dark ? 'Use light theme' : 'Use dark theme'" @click="workspace.setTheme(!$vuetify.theme.dark)"><v-icon>{{ $vuetify.theme.dark ? workspace.icons.sun : workspace.icons.moon }}</v-icon></v-btn><v-btn icon aria-label="Sign out" title="Sign out" :disabled="workspace.connection.demo" @click="workspace.connection.logout()"><v-icon>{{ workspace.icons.logout }}</v-icon></v-btn></div></header>
        <nav class="mobile-navigation" aria-label="Mobile navigation"><a href="#/devices">Devices</a><a href="#/activity">Activity</a><button type="button" @click="workspace.mobileNav = !workspace.mobileNav">More</button></nav>
        <nav v-if="workspace.mobileNav" class="mobile-more"><a v-for="item in navigation" :key="item.id" :href="'#/' + item.id" @click="workspace.mobileNav = false">{{ item.label }}</a></nav>
        <main ref="content" tabindex="-1">
          <div class="page-heading"><h1>{{ workspace.pageTitle }}</h1><div class="page-tools"><template v-if="workspace.view === 'history'"><v-btn small outlined :loading="workspace.historyLoading" @click="workspace.loadHistory">Refresh history</v-btn><v-btn small outlined :disabled="!workspace.events.length" @click="workspace.exportHistory">Export</v-btn></template><v-btn v-if="workspace.view === 'profiles' && workspace.core" small outlined color="primary" :disabled="workspace.blocked || workspace.busy" @click="workspace.core.openCustomProfile()">Custom profile</v-btn></div></div>
          <v-alert v-if="workspace.state.error && !workspace.state.needsLogin" dense text type="error">{{ workspace.state.error }}</v-alert>
          <v-alert v-if="workspace.core && workspace.core.errorMessage" dense text type="error">{{ workspace.core.errorMessage }}</v-alert>
          <v-alert v-if="workspace.state.notice" dense text type="info">{{ workspace.state.notice }}</v-alert>
          <v-alert v-if="workspace.writeBlockReason && !workspace.state.needsLogin" dense text type="info">{{ workspace.writeBlockReason }}</v-alert>
          <login-view v-if="workspace.state.needsLogin || workspace.view === 'login'" :workspace="workspace" />
          <template v-else-if="workspace.core">
            <devices-view v-if="workspace.view === 'devices' || workspace.view === 'add-device'" :workspace="workspace" />
            <device-detail-view v-else-if="workspace.view === 'device'" :workspace="workspace" />
            <host-versions v-else-if="workspace.view === 'klipper'" :engine="workspace.core" />
            <activity-view v-else-if="workspace.view === 'activity'" :workspace="workspace" />
            <history-view v-else-if="workspace.view === 'history'" :workspace="workspace" />
            <profiles-view v-else-if="workspace.view === 'profiles'" :workspace="workspace" />
            <profile-editor-view v-else-if="workspace.view === 'profile-editor' && workspace.core.profileEditorOpen" :core="workspace.core" />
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
import LoginView from './views/LoginView.vue'
import ActivityView from './views/ActivityView.vue'
import HostVersions from './HostVersions.vue'
import ConfirmationView from './views/workflows/ConfirmationView.vue'
import UpdateReviewView from './views/workflows/UpdateReviewView.vue'
import BulkReviewView from './views/workflows/BulkReviewView.vue'
import ProfileEditorView from './views/workflows/ProfileEditorView.vue'
@Component({ components: { DevicesView, DeviceDetailView, HistoryView, ProfilesView, LoginView, ActivityView, HostVersions, ConfirmationView, UpdateReviewView, BulkReviewView, ProfileEditorView } })
export default class App extends Vue {
  workspace: WorkspaceStore | null = null
  navigation = [{ id: 'devices', label: 'Devices' }, { id: 'klipper', label: 'Klipper / Kalico' }, { id: 'activity', label: 'Activity' }, { id: 'history', label: 'History' }, { id: 'profiles', label: 'Hardware profiles' }]
  mounted() { this.workspace = new WorkspaceStore({ parent: this }); this.workspace.start() }
  beforeDestroy() { this.workspace?.$destroy() }
  focusContent() { (this.$refs.content as HTMLElement | undefined)?.focus() }
}
</script>
