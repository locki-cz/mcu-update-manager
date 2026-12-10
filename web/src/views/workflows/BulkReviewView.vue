<template><review-page v-model="core.updateAllConfirmed" title="Review bulk firmware update" :fields="fields" summary="Only the listed eligible MCUs will be updated. Other devices, including vendor-managed and legacy devices, are not included. Klipper will stop during the update." :blocked="blocked" action="Start update" @cancel="core.bulkReviewOpen = false" @proceed="core.updateAllWithAldis"><ul class="review-device-list"><li v-for="name in core.pendingUpdateNames" :key="name"><strong>{{ name }}</strong> · {{ installed(name) }}</li></ul></review-page></template>
<script lang="ts">
import { Component, Prop, Vue } from 'vue-property-decorator'
import FirmwareController from '../../services/FirmwareController'
import ReviewPage from '../../components/firmware/ReviewPage.vue'
@Component({ components: { ReviewPage } })
export default class BulkReviewView extends Vue {
  @Prop({ required: true }) readonly core!: InstanceType<typeof FirmwareController>
  get fields() { return [{ label: 'Target', value: this.core.aldisHostVersion || 'Unknown' }, { label: 'Devices', value: String(this.core.pendingUpdateNames.length) }] }
  installed(name: string) { return this.core.devices.find(device => this.core.aldisDevice(device)?.name === name)?.firmware_version || 'Installed version unknown' }
  get blocked() { return this.core.busy || this.core.aldisRunning ? 'Another operation is in progress.' : this.core.printerIsPrinting ? 'A fresh idle printer state is required. Demo mode is read-only.' : '' }
}
</script>
