<template>
  <collapsable-card :title="title" :icon="icon" :collapsable="collapsible" :class="['mcu-fluidd-panel', cardClass, marginBottom ? 'mb-4' : '']">
    <template #menu><div class="d-flex align-center"><slot name="buttons" /></div></template>
    <slot />
  </collapsable-card>
</template>

<script lang="ts">
import { Component, Prop, Vue } from 'vue-property-decorator'
import CollapsableCard from '@/components/common/CollapsableCard.vue'

@Component({ components: { CollapsableCard } })
export default class McuPanel extends Vue {
  @Prop({ required: true }) readonly title!: string
  @Prop({ default: '' }) readonly icon!: string
  @Prop({ default: true }) readonly collapsible!: boolean
  @Prop({ default: true }) readonly marginBottom!: boolean
  @Prop({ default: '' }) readonly cardClass!: string
}
</script>

<style scoped>
@media (max-width: 600px) {
  .mcu-fluidd-panel ::v-deep .collapsable-card-title > .row {
    flex-wrap: wrap !important;
  }
  .mcu-fluidd-panel ::v-deep .collapsable-card-title > .row > .col:first-child {
    flex-basis: 100%;
    white-space: normal !important;
    overflow-wrap: anywhere;
  }
  .mcu-fluidd-panel ::v-deep .collapsable-card-title > .row > .col-auto {
    margin-left: auto;
  }
}
</style>
