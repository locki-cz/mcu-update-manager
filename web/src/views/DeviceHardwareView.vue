<template>
<section v-if="workspace.core && workspace.selectedDevice"><div data-workflow-body>
        <v-select :value="workspace.core.selectedHardwareProfile(workspace.selectedDevice)" :items="workspace.core.hardwareProfileOptions(workspace.selectedDevice)" item-text="label" item-value="value" label="Hardware profile" outlined dense :disabled="workspace.busy || workspace.blocked" @change="workspace.chooseProfile" />
        <v-alert v-if="workspace.core.isCartographer(workspace.selectedDevice)" dense text type="info">Cartographer uses vendor firmware, not a Klipper / Kalico build. Verify the probe model and its {{ workspace.selectedDevice.transport === 'can' ? 'CAN' : 'USB' }} connection.</v-alert>
        <template v-if="workspace.core.isCartographer(workspace.selectedDevice)">
          <v-select :value="workspace.core.cartographerRevision(workspace.selectedDevice)" :items="revisionOptions" item-text="label" item-value="value" label="Cartographer hardware revision" outlined dense :disabled="workspace.busy || workspace.blocked" @change="workspace.core.setCartographerRevision(workspace.selectedDevice, $event)" />
          <p>V2 / V3 use the v2-v3 firmware family. V4.0 / V4.1 use ADXL345; V4.2 uses LIS2DW and requires firmware 6.3.0 or later.</p>
          <a href="https://docs.cartographer3d.com/cartographer-probe/which-version/" target="_blank" rel="noopener noreferrer">Identify your Cartographer revision</a>
          <p>V1 (RP2040) requires legacy firmware and is not supported by this updater.</p>
        </template>
        <template v-else>
          <v-alert v-if="workspace.selectedProfile?.verification?.ready === false" dense text type="warning"><div v-for="reason in workspace.selectedProfile.verification.reasons" :key="reason">{{ reason }}</div></v-alert>
          <template v-for="section in workspace.settingsSections"><h3 :key="section">{{ section === 'klipper' ? 'Klipper / Kalico' : 'Katapult' }}</h3><dl :key="section + '-rows'" class="details"><template v-for="row in workspace.core.profileSettingsRows(workspace.selectedProfile?.settings?.[section])"><dt :key="row.label">{{ row.label }}</dt><dd :key="row.label + '-value'">{{ row.value }}</dd></template></dl></template>
        </template>
        <v-checkbox v-model="workspace.hardwareChecked" :label="workspace.core.isCartographer(workspace.selectedDevice) ? 'I checked the Cartographer model and USB / CAN connection.' : 'I checked the board revision, MCU, pins and offsets against the hardware.'" :disabled="workspace.blocked || workspace.busy" />
      </div>
<footer data-workflow-actions><v-btn v-if="!workspace.core.isCartographer(workspace.selectedDevice)" text color="primary" :disabled="workspace.blocked || workspace.busy || !workspace.selectedProfile?.custom_template" @click="workspace.core.openCustomProfile(workspace.core.selectedHardwareProfile(workspace.selectedDevice), false, workspace.selectedDevice.id)">Customize</v-btn><v-spacer /><v-btn text @click="workspace.deviceTab('overview')">Cancel</v-btn><v-btn color="primary" :disabled="workspace.blocked || workspace.busy || !workspace.hardwareChecked || !workspace.core.canConfirmHardwareProfile(workspace.selectedDevice)" @click="workspace.confirmHardware">Confirm hardware</v-btn></footer></section>
</template>
<script lang="ts">
import { Component, Prop, Vue } from 'vue-property-decorator'
import WorkspaceStore from '../stores/WorkspaceStore'
import CartographerControls from '../CartographerControls.vue'
@Component({ components: { CartographerControls } })
export default class DeviceHardwareView extends Vue {
  @Prop({ required: true }) readonly workspace!: InstanceType<typeof WorkspaceStore>
  get revisionOptions() {
    return this.workspace.selectedDevice?.vendor_firmware?.hardware?.revision_options ?? [
      { value: 'v2', label: 'V2' }, { value: 'v3', label: 'V3' },
      { value: 'v4.0', label: 'V4 / V4.0' }, { value: 'v4.1', label: 'V4.1' }, { value: 'v4.2', label: 'V4.2' },
    ]
  }
}
</script>
