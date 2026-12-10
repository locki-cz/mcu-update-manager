<template>
<section><div data-workflow-body><pre class="log-output">{{ workspace.logText }}</pre></div></section>
</template>
<script lang="ts">
import { Component, Prop, Vue } from 'vue-property-decorator'
import WorkspaceStore from '../stores/WorkspaceStore'
import CartographerControls from '../CartographerControls.vue'
@Component({ components: { CartographerControls } })
export default class DeviceLogsView extends Vue {
  @Prop({ required: true }) readonly workspace!: InstanceType<typeof WorkspaceStore>
}
</script>
