<template>
<section v-if="workspace.view === 'settings'" class="settings-view"><h2>Connection and safety</h2><dl class="settings-details"><dt>Moonraker</dt><dd>{{ workspace.state.connected ? 'Connected' : 'Disconnected' }}</dd><dt>Backend protocol</dt><dd>{{ workspace.state.protocol || 'Unavailable' }}</dd><dt>Operation worker</dt><dd>{{ workspace.state.worker ? 'Ready' : 'Not ready' }}</dd><dt>Aldis</dt><dd>{{ workspace.core && !workspace.core.aldisBlocker ? 'Available' : (workspace.core && workspace.core.aldisMessage) || 'Not available' }}</dd><dt>Printer state</dt><dd>{{ workspace.state.printState }}</dd><dt>Firmware operations</dt><dd>{{ workspace.blocked ? 'Blocked' : 'Available while idle' }}</dd><dt>Application</dt><dd>{{ workspace.appVersion }}</dd></dl><v-divider class="my-6" /><h2>Appearance</h2><v-switch :input-value="$vuetify.theme.dark" label="Dark theme" hide-details @change="workspace.setTheme" /><v-divider class="my-6" /><h2>Session</h2><v-btn small outlined :disabled="workspace.connection.demo" @click="workspace.connection.logout()"><v-icon small left>{{ workspace.icons.logout }}</v-icon>Sign out</v-btn></section>
</template>
<script lang="ts">
import { Component, Prop, Vue } from 'vue-property-decorator'
import WorkspaceStore from '../stores/WorkspaceStore'
import CartographerControls from '../CartographerControls.vue'
@Component({ components: { CartographerControls } })
export default class SettingsView extends Vue {
  @Prop({ required: true }) readonly workspace!: InstanceType<typeof WorkspaceStore>
}
</script>
