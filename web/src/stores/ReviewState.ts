import { Component, Vue, Watch } from 'vue-property-decorator'
import type { ReviewDetails } from '../types/review'

@Component
export default class ReviewState extends Vue {
  reviewOpen = false
  reviewMessage = ''
  reviewAccepted = false
  reviewDetails: ReviewDetails = { title: 'Review operation', fields: [] }
  reviewResolver: ((confirmed: boolean) => void) | null = null
  @Watch('reviewMessage')
  @Watch('reviewDetails', { deep: true }) invalidateReview() { this.reviewAccepted = false }

  confirmAction(message: string, details?: ReviewDetails): Promise<boolean> {
    if (this.reviewResolver) return Promise.resolve(false)
    this.reviewMessage = message
    this.reviewDetails = details || { title: 'Review operation', fields: [] }
    this.reviewAccepted = false
    this.reviewOpen = true
    return new Promise(resolve => { this.reviewResolver = resolve })
  }
  resolveConfirmation(confirmed: boolean) {
    const resolve = this.reviewResolver
    this.reviewResolver = null
    this.reviewOpen = false
    this.reviewAccepted = false
    if (resolve) resolve(confirmed)
  }
}
