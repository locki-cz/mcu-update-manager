<template>
<section v-if="workspace.selectedDevice"><div data-workflow-body><pre class="connection-snippet">{{ workspace.selectedDevice.printer_cfg_snippet || workspace.connectionSnippet(workspace.selectedDevice) }}</pre></div>
<footer data-workflow-actions><v-btn text color="primary" @click="workspace.copyConnection">Copy</v-btn><v-spacer /><v-btn text @click="workspace.deviceTab('overview')">Close</v-btn></footer></section>
</template>
<script lang="ts">
import { Component, Prop, Vue } from 'vue-property-decorator'
import WorkspaceStore from '../stores/WorkspaceStore'
import CartographerControls from '../CartographerControls.vue'
@Component({ components: { CartographerControls } })
export default class DeviceConnectionView extends Vue {
  @Prop({ required: true }) readonly workspace!: InstanceType<typeof WorkspaceStore>
}
</script>
