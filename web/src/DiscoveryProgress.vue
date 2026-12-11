<template>
  <div v-if="active" class="discovery-progress" role="status" aria-live="polite" aria-busy="true">
    <div><v-icon small color="primary" class="scan-spin">{{ radar }}</v-icon><span>Scanning USB, DFU / BOOTSEL and CAN devices...</span></div>
    <v-progress-linear indeterminate color="primary" height="3" aria-label="Device discovery in progress" />
  </div>
</template>
<script lang="ts">
import { Component, Prop, Vue } from 'vue-property-decorator'
import { mdiRadar } from '@mdi/js'
@Component
export default class DiscoveryProgress extends Vue {
  @Prop({ default: false }) readonly active!: boolean
  radar = mdiRadar
}
</script>
