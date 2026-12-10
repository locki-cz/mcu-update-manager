<template>
  <section class="review-page">
    <h2>{{ title }}</h2>
    <div data-workflow-body>
      <dl v-if="fields.length" class="details"><template v-for="(field, index) in fields"><dt :key="index + '-label'">{{ field.label }}</dt><dd :key="index + '-value'">{{ field.value }}</dd></template></dl>
      <v-alert v-if="summary" dense text type="warning" class="review-summary">{{ summary }}</v-alert>
      <slot />
      <p v-if="blocked" role="status">{{ blocked }}</p>
      <v-checkbox :input-value="value" :label="acknowledgement" hide-details @change="$emit('input', $event)" />
    </div>
    <footer data-workflow-actions><v-btn text @click="$emit('cancel')">Abort</v-btn><v-spacer /><v-btn text color="primary" :disabled="!value || !!blocked" @click="$emit('proceed')">{{ action }}</v-btn></footer>
  </section>
</template>
<script lang="ts">
import { Component, Prop, Vue } from 'vue-property-decorator'
import type { ReviewField } from '../../types/review'
@Component
export default class ReviewPage extends Vue {
  @Prop({ default: 'Review operation' }) readonly title!: string
  @Prop({ default: () => [] }) readonly fields!: ReviewField[]
  @Prop({ default: '' }) readonly summary!: string
  @Prop({ default: '' }) readonly blocked!: string
  @Prop({ default: 'I understand the risks' }) readonly acknowledgement!: string
  @Prop({ default: 'Continue' }) readonly action!: string
  @Prop({ default: false }) readonly value!: boolean
}
</script>
