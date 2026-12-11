<template>
  <section class="setup-page">
    <ol class="setup-steps" aria-label="Setup progress"><li v-for="(label, index) in core.wizardSteps" :key="label" :aria-current="core.wizardStage === index ? 'step' : undefined"><span>{{ index + 1 }}</span>{{ label }}</li></ol>
    <v-alert v-if="core.wizardResumeNotice" dense text type="info">{{ core.wizardResumeNotice }}</v-alert>
    <div data-workflow-body>
      <section v-if="core.wizardStage === 0">
        <h2>Identify your hardware</h2>
        <v-alert dense text type="warning">Choose the exact board revision and processor. A DFU USB ID does not identify the board.</v-alert>
        <v-select v-model="core.wizardVendor" :items="core.wizardVendors" label="Manufacturer" outlined dense @change="core.wizardProfileId = ''; core.wizardTarget = ''" />
        <v-autocomplete v-model="core.wizardProfileId" :items="core.wizardProfileOptions" item-text="label" item-value="value" label="Board and revision" outlined dense @change="core.wizardTarget = ''" />
        <p v-if="core.wizardProcessor">Processor: {{ core.wizardProcessor }}. Verify the marking on your board.</p>
        <v-btn v-if="core.wizardProfile?.custom_template" text color="primary" @click="core.openCustomProfile(core.wizardProfileId)"><v-icon left small>{{ core.mdiContentCopy }}</v-icon>Customize profile</v-btn>
      </section>
      <section v-else-if="core.wizardStage === 1">
        <h2>Connection and firmware target</h2>
        <p>{{ core.wizardProfile?.name }}</p>
        <v-radio-group v-model="core.wizardApplicationMode" label="Installation path"><v-radio label="Start from DFU / BOOTSEL" :value="false" /><v-radio v-if="core.wizardUsbSupported" label="Use existing USB Katapult" :value="true" /></v-radio-group>
        <v-select v-if="!core.wizardApplicationMode" v-model="core.wizardTarget" :items="core.wizardTargets" item-text="label" item-value="value" label="Firmware to flash" outlined dense :disabled="!core.wizardTargets.length" />
        <v-alert v-if="!core.wizardProfile?.verification?.ready" dense text type="warning">Complete and review the build settings in a custom profile before continuing.</v-alert>
        <v-alert v-if="!core.wizardApplicationMode && !core.wizardProfile?.supports_dfu" dense text type="warning">Board instructions are available, but automatic initial flashing is not supported for this profile.</v-alert>
        <p v-if="core.wizardApplicationMode">Klipper / Kalico will be installed through USB Katapult. The application connection will be {{ core.wizardProfile?.settings?.klipper?.communication }}.</p>
        <p v-else-if="core.wizardTarget.startsWith('katapult:')">This installs Katapult only. Reconnect the board as instructed, then continue with the application firmware.</p>
      </section>
      <section v-else-if="core.wizardStage === 2">
        <h2>{{ core.wizardKatapultFlashed ? 'Reconnect after Katapult' : 'Connect and detect the board' }}</h2>
        <v-alert v-if="core.wizardKatapultFlashed" dense text type="success">The backend verified the Katapult installation for this profile. Klipper / Kalico has not been installed yet.</v-alert>
        <p v-if="core.wizardKatapultFlashed">With programming finished, disconnect USB and separate board power before removing any BOOT/BOOT0 jumper fitted for DFU. Release BOOT/BOOTSEL and follow the board-specific reconnection steps below. Do not remove unrelated jumpers.</p>
        <ol v-if="core.wizardKatapultFlashed"><li v-for="(step, index) in core.wizardReconnectSteps" :key="index">{{ step }}</li></ol>
        <template v-else-if="!core.wizardApplicationMode"><h3>{{ core.wizardProfile?.initial_flash?.boot_vid_pid ? 'Enter BOOTSEL mode' : 'Enter DFU mode' }}</h3><ol v-if="core.wizardProfile?.initial_flash?.physical_steps?.length"><li v-for="(step, index) in core.wizardProfile.initial_flash.physical_steps" :key="index">{{ step }}</li></ol><p v-else>Consult the manufacturer's guide for this exact revision before continuing. With power disconnected, identify its BOOT/BOOT0 jumper or BOOT/BOOTSEL button. Follow the documented boot procedure, reconnect with the required power, then scan again. Not every board uses a jumper.</p></template>
        <p v-else>Connect the board running USB Katapult. Remove any BOOT jumper used to enter DFU, release BOOT/BOOTSEL, and reconnect with the required power.</p>
        <a v-if="core.wizardSourceUrl" :href="core.wizardSourceUrl" target="_blank" rel="noopener noreferrer">Board documentation and images</a>
        <div class="mt-4"><v-btn outlined color="primary" :aria-busy="core.scanning ? 'true' : 'false'" :disabled="core.busy || core.printerIsPrinting || core.scanning" @click="core.scanForWizard"><v-icon left small :class="{ 'scan-spin': core.scanning }">{{ core.mdiRadar }}</v-icon>Scan for devices</v-btn></div>
        <discovery-progress :active="core.scanning" />
        <p v-if="core.wizardScanned">DFU: {{ core.detectedDfuCount }} · BOOTSEL: {{ core.detectedBootselCount }} · CAN Katapult: {{ core.wizardKatapultNodes.length }}</p>
        <v-select v-if="core.wizardApplicationMode" v-model="core.wizardUsbSerial" :items="core.wizardUsbCandidates" label="Install application via existing USB Katapult" outlined dense class="mt-4" :disabled="!core.wizardScanned || !core.wizardUsbCandidates.length" />
        <v-select v-else v-model="core.wizardDeviceId" :items="core.wizardDfuDevices" item-text="label" item-value="value" :label="core.wizardProfile?.initial_flash?.boot_vid_pid ? 'BOOTSEL device' : 'DFU device'" outlined dense class="mt-4" :disabled="!core.wizardScanned || !core.wizardDfuDevices.length" />
        <v-alert v-if="core.wizardKatapultFlashed && !core.wizardApplicationMode" dense text type="warning">Existing CAN Katapult application installation is not supported by this wizard. No firmware will be flashed automatically. Use the supported device workflow or consult the board guide.</v-alert>
        <p v-else-if="core.wizardScanned && !core.wizardCanContinue">No matching bootloader device selected. Check power, cables and the boot procedure, then scan again. Discovery alone cannot confirm the board model.</p>
        <p v-else-if="!core.wizardScanned">Run a fresh scan before choosing the device.</p>
      </section>
      <section v-else>
        <h2>Review configuration</h2>
        <dl class="details"><dt>Board</dt><dd>{{ core.wizardProfile?.name }}</dd><dt>Device</dt><dd>{{ core.wizardApplicationMode ? core.wizardUsbSerial : core.wizardDeviceId }}</dd><dt>Operation</dt><dd>{{ core.wizardApplicationMode ? 'Install Klipper / Kalico via USB Katapult' : core.wizardTarget.startsWith('katapult:') ? 'Install Katapult bootloader' : 'Install application firmware' }}</dd></dl>
        <h3>{{ !core.wizardApplicationMode && core.wizardTarget.startsWith('katapult:') ? 'Klipper / Kalico settings (for the next step)' : 'Klipper / Kalico settings' }}</h3>
        <dl class="details"><template v-for="row in core.profileSettingsRows(core.wizardApplicationMode ? core.wizardProfile?.settings?.klipper : core.wizardKlipperSettings)"><dt :key="row.label">{{ row.label }}</dt><dd :key="row.label + '-value'">{{ row.value }}</dd></template></dl>
        <template v-if="!core.wizardApplicationMode && core.wizardTarget.startsWith('katapult:')"><h3>Katapult settings (flashed in this step)</h3><dl class="details"><template v-for="row in core.profileSettingsRows(core.wizardKatapultSettings)"><dt :key="row.label">{{ row.label }}</dt><dd :key="row.label + '-value'">{{ row.value }}</dd></template></dl><h3>After flashing Katapult</h3><p>Wait until programming has finished. Before reconnecting, disconnect USB and separate board power, remove any BOOT/BOOT0 jumper fitted for DFU, and release BOOT/BOOTSEL. Follow the board-specific steps below; do not remove unrelated power or interface jumpers.</p><ol><li v-for="(step, index) in core.wizardReconnectSteps" :key="index">{{ step }}</li></ol></template>
        <v-alert dense text type="warning" class="mt-4">Verify the processor, pins, offsets and connection against your hardware. Klipper may be stopped during programming. Do not disconnect power while flashing.</v-alert>
        <v-checkbox v-model="core.wizardConfirmed" label="I verified the board revision, processor, connection and firmware settings" hide-details />
      </section>
    </div>
    <p v-if="core.printerIsPrinting" role="status">Firmware changes and discovery require a fresh idle printer state and a connected backend. Demo mode is read-only.</p>
    <footer data-workflow-actions><v-btn text @click="core.cancelSetup">Cancel setup</v-btn><v-spacer /><v-btn v-if="core.wizardStage > 0" outlined :disabled="core.busy" @click="core.previousWizardStage">Back</v-btn><v-btn v-if="core.wizardStage < 3" color="primary" :disabled="!core.wizardCanContinue || core.busy" @click="core.nextWizardStage">Next</v-btn><v-btn v-else-if="core.wizardApplicationMode" color="warning" :disabled="!core.wizardConfirmed || !core.wizardScanned || !core.wizardUsbCandidates.includes(core.wizardUsbSerial) || core.busy || core.printerIsPrinting" @click="core.flashUsbApplication">Flash Klipper / Kalico</v-btn><v-btn v-else color="warning" :disabled="!core.wizardCanFlash" @click="core.flashFromWizard">Build and flash</v-btn></footer>
  </section>
</template>
<script lang="ts">
import { Component, Prop, Vue } from 'vue-property-decorator'
import FirmwareController from '../../services/FirmwareController'
import DiscoveryProgress from '../../DiscoveryProgress.vue'
@Component({ components: { DiscoveryProgress } })
export default class SetupView extends Vue {
  @Prop({ required: true }) readonly core!: InstanceType<typeof FirmwareController>
}
</script>
