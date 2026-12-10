import { describe, expect, it } from 'vitest'
import { setupDraft } from './setup-draft'
describe('setup draft boundary', () => {
  it('retains choices but never tokens, identities or acknowledgements', () => {
    expect(setupDraft({ vendor: 'BTT', profileId: 'manta', target: 'katapult:usb', confirmed: true, confirmation_token: 'secret', deviceId: 'other', wizardKatapultFlashed: true }))
      .toEqual({ vendor: 'BTT', profileId: 'manta', target: 'katapult:usb' })
  })
  it('rejects malformed or oversized session state', () => {
    for (const value of [null, [], {}, { vendor: true, profileId: 'x', target: '' }, { vendor: 'x'.repeat(257), profileId: '', target: '' }]) expect(setupDraft(value)).toBeNull()
  })
})
