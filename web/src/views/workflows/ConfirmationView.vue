<template><review-page v-model="core.reviewAccepted" :title="core.reviewDetails.title" :fields="core.reviewDetails.fields" :summary="core.reviewMessage" @cancel="core.resolveConfirmation(false)" @proceed="core.resolveConfirmation(true)" /></template>
<script lang="ts">
import { Component, Prop, Vue } from 'vue-property-decorator'
import FirmwareController from '../../services/FirmwareController'
import ReviewPage from '../../components/firmware/ReviewPage.vue'
@Component({ components: { ReviewPage } })
export default class ConfirmationView extends Vue { @Prop({ required: true }) readonly core!: InstanceType<typeof FirmwareController> }
</script>
