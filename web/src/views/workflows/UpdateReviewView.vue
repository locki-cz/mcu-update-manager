<template><review-page v-model="core.singleUpdateConfirmed" :title="core.singleUpdateKind === 'downgrade' ? 'Review firmware downgrade' : 'Review firmware update'" :fields="fields" :summary="summary" :blocked="blocked" :action="core.singleUpdateKind === 'downgrade' ? 'Start downgrade' : 'Start update'" @cancel="core.updateReviewOpen = false" @proceed="core.confirmSingleUpdate" /></template>
<script lang="ts">
import { Component, Prop, Vue } from 'vue-property-decorator'
import FirmwareController from '../../services/FirmwareController'
import ReviewPage from '../../components/firmware/ReviewPage.vue'
@Component({ components: { ReviewPage } })
export default class UpdateReviewView extends Vue {
  @Prop({ required: true }) readonly core!: InstanceType<typeof FirmwareController>
  get fields() { return [{ label: 'Device', value: this.core.singleUpdateDeviceName }, { label: 'Installed', value: this.core.devices.find(device => device.id === this.core.singleUpdateDeviceId)?.firmware_version || 'Unknown' }, { label: 'Target', value: this.core.singleUpdateTarget }, ...(this.core.singleUpdateProfileName ? [{ label: 'Profile', value: this.core.singleUpdateProfileName }] : []), ...(this.core.singleUpdateSourceCommit ? [{ label: 'Source commit', value: this.core.singleUpdateSourceCommit }] : []), ...this.core.singleUpdateSettings] }
  get summary() { return this.core.singleUpdateKind === 'downgrade' ? 'This will downgrade firmware. An incompatible configuration or bootloader can leave the device unavailable. Verify the target and prepare a recovery method. Klipper will stop during the update.' : 'Firmware will be built and flashed for the selected device. Klipper will stop during the update.' }
  get blocked() { return this.core.busy || this.core.aldisRunning ? 'Another operation is in progress.' : this.core.printerIsPrinting ? 'A fresh idle printer state is required. Demo mode is read-only.' : '' }
}
</script>
