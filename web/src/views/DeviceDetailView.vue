<template>
  <section v-if="device && core" class="device-page">
    <a href="#/devices">Back to devices</a><h2 class="mt-4">{{ device.id }}</h2><p>{{ core.basicHardwareName(device) }}</p>
    <nav class="device-tabs" aria-label="Device sections"><a v-for="tab in tabs" :key="tab" :href="'#/' + path(device.id, tab)" :aria-current="workspace.route.tab === tab ? 'page' : undefined">{{ tab }}</a></nav>
    <section v-if="workspace.route.tab === 'overview'">
      <dl class="details"><dt>Processor</dt><dd>{{ device.detected_chip || 'Unknown' }}</dd><dt>Connection</dt><dd>{{ workspace.connectionLabel(device) }}</dd><dt>Installed</dt><dd>{{ device.firmware_version || 'Unknown' }}</dd><dt>Hardware profile</dt><dd>{{ workspace.selectedProfile?.name || 'Not selected' }}</dd></dl>
      <v-alert dense text :type="device.confirmed_by_user ? 'success' : 'warning'">{{ device.confirmed_by_user ? 'Hardware confirmed' : 'Hardware confirmation required' }}</v-alert>
      <p v-if="core.aldisDevice(device)?.message">{{ core.aldisDevice(device)?.message }}</p>
      <v-btn v-if="workspace.isUpdate(device)" outlined color="primary" :disabled="workspace.blocked || workspace.busy" @click="workspace.updateDevice(device)">Review update</v-btn>
      <v-btn text @click="workspace.deviceHistory(device.id)">Device history</v-btn>
    </section>
    <section v-else-if="workspace.route.tab === 'firmware'">
      <cartographer-controls v-if="core.isCartographer(device)" :engine="core" :device="device" />
      <template v-else><h3>Saved firmware images</h3><v-select :value="core.selectedArtifactRef(device)" :items="core.artifactHistoryOptions(device)" item-text="text" item-value="value" label="Firmware image" outlined dense @change="core.setSelectedArtifactRef(device, $event)" /><p v-if="!device.artifact_history?.length">No retained image is available for this device.</p><v-btn outlined color="primary" :disabled="workspace.blocked || workspace.busy || !device.confirmed_by_user || !core.selectedArtifactRef(device)" @click="core.flashSelectedArtifact(device)">Review rollback</v-btn></template>
    </section>
    <device-hardware-view v-else-if="workspace.route.tab === 'hardware'" :workspace="workspace" />
    <device-connection-view v-else-if="workspace.route.tab === 'connection'" :workspace="workspace" />
    <device-logs-view v-else-if="workspace.route.tab === 'logs'" :workspace="workspace" />
    <section v-else><h3>Device actions</h3><v-btn text :disabled="workspace.blocked || workspace.busy || !device.actions?.can_verify" @click="core.runDeviceAction('verify', device)">Verify connection</v-btn><v-btn text :disabled="workspace.blocked || workspace.busy || !device.actions?.can_build" @click="core.runDeviceAction('build', device)">Build</v-btn><v-btn text color="warning" :disabled="workspace.blocked || workspace.busy || !core.canFlashDevice(device)" @click="core.flashDevice(device)">Review flash</v-btn><v-btn v-if="core.aldisCanDowngrade(device)" text color="warning" :disabled="workspace.blocked || workspace.busy" @click="core.downgradeWithAldis(device)">Review downgrade</v-btn></section>
  </section>
  <section v-else><v-alert dense text type="warning">This device is not in the current inventory. No other device has been selected in its place.</v-alert><a href="#/devices">Back to devices</a></section>
</template>
<script lang="ts">
import { Component, Prop, Vue } from 'vue-property-decorator'
import WorkspaceStore from '../stores/WorkspaceStore'
import { devicePath, deviceTabs } from '../router'
import CartographerControls from '../CartographerControls.vue'
import DeviceHardwareView from './DeviceHardwareView.vue'
import DeviceConnectionView from './DeviceConnectionView.vue'
import DeviceLogsView from './DeviceLogsView.vue'
@Component({ components: { CartographerControls, DeviceHardwareView, DeviceConnectionView, DeviceLogsView } })
export default class DeviceDetailView extends Vue {
  @Prop({ required: true }) readonly workspace!: WorkspaceStore
  tabs = deviceTabs
  path = devicePath
  get device() { return this.workspace.selectedDevice }
  get core() { return this.workspace.core }
}
</script>
