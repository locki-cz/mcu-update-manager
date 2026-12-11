<template>
  <section class="cartographer-controls inspector-section">
    <h3>Cartographer firmware</h3>
    <dl class="details cartographer-hardware">
      <dt>Probe generation</dt><dd>{{ device.vendor_firmware?.hardware?.generation?.toUpperCase() || device.vendor_firmware?.probe_version?.toUpperCase() || 'Unknown' }}</dd>
      <dt>Hardware revision</dt><dd>{{ device.vendor_firmware?.hardware?.revision || 'Not reported' }}</dd>
      <dt>Running firmware</dt><dd>{{ device.vendor_firmware?.current_version || device.firmware_version || 'Unknown' }}</dd>
      <dt>Accelerometer (config)</dt><dd>{{ device.vendor_firmware?.hardware?.configured_accelerometer || (device.vendor_firmware?.hardware?.accelerometer_status === 'conflicting' ? 'Conflicting configuration' : 'Not identified') }}</dd>
    </dl>
    <v-select v-if="engine.isCartographerDfu(device)" :value="engine.cartographerRevision(device)" :items="device.vendor_firmware?.hardware?.revision_options || revisionOptions" item-text="label" item-value="value" label="Cartographer hardware revision" outlined dense :disabled="busy" @change="engine.setCartographerRevision(device, $event)" />
    <v-alert v-else-if="!device.vendor_firmware?.hardware?.confirmed_revision" dense text type="warning">Confirm the exact physical revision in Hardware settings before updating firmware.</v-alert>
    <v-select v-if="!engine.isCartographerDfu(device)" :value="selectedKey" :items="engine.cartographerVersionOptions(device)"
      item-text="label" item-value="value" label="Cartographer firmware" outlined dense hide-details
      :disabled="busy || !engine.cartographerVersionOptions(device).length" @change="engine.setCartographerFirmwareKey(device, $event)" />
    <v-alert v-if="device.vendor_firmware?.status !== 'ok'" dense text type="warning" class="mt-3">{{ device.vendor_firmware?.message || 'Cartographer firmware images are not available. Check the firmware repository.' }}</v-alert>
    <v-alert v-if="!device.config_source" dense text type="warning" class="mt-3">Not in printer.cfg</v-alert>
    <v-alert v-if="engine.isCartographerPendingCan(device)" dense text :type="device.canbus_uuid ? 'info' : 'warning'" class="mt-3">{{ device.workflow?.message || (device.canbus_uuid ? 'CAN UUID detected. Confirm this is the probe you reconnected.' : 'Waiting for the probe to reconnect over CAN.') }}</v-alert>
    <v-progress-linear v-if="engine.isCartographerFlashing(device)" indeterminate height="3" class="mt-3" />
    <div v-for="step in engine.activeCartographerWorkflowSteps(device)" :key="step.key" class="cartographer-step">
      <v-icon small :color="engine.workflowStepColor(step.state)">{{ engine.workflowStepIcon(step.state) }}</v-icon><span>{{ step.label }}</span>
    </div>
    <div class="cartographer-actions">
      <v-btn v-if="engine.isCartographerCan(device)" small outlined color="primary"
        :disabled="disabled(device.actions?.vendor_flash_ready)" @click="engine.flashDevice(device)"><v-icon small left>{{ icons.flash }}</v-icon>Update CAN firmware</v-btn>
      <v-btn v-if="engine.isCartographerUsb(device)" small outlined color="primary"
        :disabled="disabled(device.actions?.cartographer_usb_update_ready)" @click="engine.updateCartographerUsbFirmware(device)"><v-icon small left>{{ icons.flash }}</v-icon>Update USB firmware</v-btn>
      <v-btn v-if="engine.isCartographerCan(device)" small outlined color="warning"
        :disabled="disabled(device.actions?.cartographer_can_to_usb_ready, false) || !engine.cartographerCanToUsbVersion(device)"
        @click="engine.flashCartographerCanToUsb(device)"><v-icon small left>{{ icons.usb }}</v-icon>CAN → USB</v-btn>
      <v-btn v-if="engine.isCartographerUsb(device)" small outlined color="warning"
        :disabled="disabled(device.actions?.cartographer_usb_to_can_ready, false)" @click="engine.switchCartographerUsbToCan(device)"><v-icon small left>{{ icons.swap }}</v-icon>USB → CAN</v-btn>
      <v-btn v-if="engine.isCartographerPendingCan(device)" small outlined color="warning"
        :disabled="disabled(device.actions?.cartographer_usb_to_can_flash_ready)" @click="engine.flashCartographerUsbToCanFirmware(device)"><v-icon small left>{{ icons.flash }}</v-icon>Flash CAN after reconnect</v-btn>
      <template v-if="engine.isCartographerDfu(device)">
        <v-btn small outlined color="warning" :disabled="disabled(device.actions?.cartographer_dfu_usb_ready, false) || !engine.cartographerDfuVersion(device, 'USB')"
          @click="engine.flashCartographerDfu(device, 'USB')"><v-icon small left>{{ icons.usb }}</v-icon>DFU → USB {{ engine.cartographerDfuVersion(device, 'USB') }}</v-btn>
        <v-btn small outlined color="warning" :disabled="disabled(device.actions?.cartographer_dfu_can_ready, false) || !engine.cartographerDfuVersion(device, 'CAN')"
          @click="engine.flashCartographerDfu(device, 'CAN')"><v-icon small left>{{ icons.swap }}</v-icon>DFU → CAN {{ engine.cartographerDfuVersion(device, 'CAN') }}</v-btn>
      </template>
    </div>
  </section>
</template>

<script lang="ts">
import { Component, Prop, Vue } from 'vue-property-decorator'
import { mdiFlash, mdiUsb, mdiSwapHorizontal } from '@mdi/js'
import McuEngine from './services/FirmwareController'
import { connection } from './connection'

type Engine = InstanceType<typeof McuEngine>
@Component
export default class CartographerControls extends Vue {
  @Prop({ required: true }) readonly engine!: Engine
  @Prop({ required: true }) readonly device!: Engine['devices'][number]
  icons = { flash: mdiFlash, usb: mdiUsb, swap: mdiSwapHorizontal }
  revisionOptions = [
    { value: 'v2', label: 'V2' }, { value: 'v3', label: 'V3' },
    { value: 'v4.0', label: 'V4 / V4.0' }, { value: 'v4.1', label: 'V4.1' }, { value: 'v4.2', label: 'V4.2' },
  ]
  get busy(): boolean { return this.engine.busy || this.engine.aldisRunning }
  get selectedKey(): string {
    const selected = this.engine.selectedCartographerFirmware(this.device)
    return selected.version ? this.engine.cartographerFirmwareKey(selected.version, selected.flavour) : ''
  }
  disabled(ready: boolean | undefined, versionRequired = true): boolean {
    return connection.blocked || connection.state.protocol !== 2 || !connection.state.worker || this.busy ||
      !ready || (versionRequired && !this.engine.selectedCartographerVersion(this.device))
  }
}
</script>
