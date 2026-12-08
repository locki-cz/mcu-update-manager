import { describe, expect, it, vi } from 'vitest'
import McuEngine from './generated/McuUpdateManagerPanel.vue'
import { commitLink, comparisonResult, filterVersions, versionTitle } from './host-versions'

describe('host version browsing', () => {
  it('separates recent commits from releases and branches', () => {
    const options = [
      { kind: 'current', value: 'current', label: 'Current' },
      { kind: 'commit', value: 'a'.repeat(40), label: 'v1-1 · Fix motion', subject: 'Fix motion' },
      { kind: 'tag', value: 'v1', label: 'v1' },
      { kind: 'branch', value: 'main', label: 'Branch main' },
    ]
    expect(filterVersions(options, 0, 'motion').map(row => row.kind)).toEqual(['commit'])
    expect(filterVersions(options, 1, '').map(row => row.kind)).toEqual(['tag'])
    expect(filterVersions(options, 2, '').map(row => row.kind)).toEqual(['branch'])
  })
  it('shows the full version separately from its full commit message', () => {
    expect(versionTitle({ kind: 'commit', value: 'x', label: 'v1-21-gabcdef · Fix A · B', subject: 'Fix A · B' })).toBe('v1-21-gabcdef')
  })
  it('links only exact GitHub repository commits without credentials', () => {
    expect(commitLink('https://github.com/KalicoCrew/kalico.git', 'a'.repeat(40))).toBe('https://github.com/KalicoCrew/kalico/commit/' + 'a'.repeat(40))
    expect(commitLink('https://secret@github.com/user/repo', 'a'.repeat(40))).toBeUndefined()
    expect(commitLink('https://github.com/user/repo', '../main')).toBeUndefined()
  })
  it('rejects malformed comparison data', () => {
    expect(() => comparisonResult({ current: 'a', selected: 'b', removed: {}, added: {} })).toThrow()
  })
  it('keeps the reviewed target when a background refresh changes the selector', async () => {
    const engine = new McuEngine()
    const selected = 'a'.repeat(40)
    engine.selectedFirmwareRef = selected
    const fetch = vi.spyOn(engine, 'fetchApi').mockResolvedValueOnce({ comparison: {
      current: 'b'.repeat(40), selected, removed: { count: 0, commits: [] }, added: { count: 0, commits: [] },
    } }).mockResolvedValueOnce({ status: 'queued', job_id: 'test-job' })
    vi.spyOn(engine, 'confirmAction').mockImplementation(async () => { engine.selectedFirmwareRef = 'main'; return true })
    vi.spyOn(engine, 'openOperationDialog').mockImplementation(() => {})
    vi.spyOn(engine, 'startProgressRefresh').mockImplementation(() => {})
    vi.spyOn(engine, 'refreshOperation').mockResolvedValue()
    await engine.switchFirmwareRef()
    expect(JSON.parse(String(fetch.mock.calls[0][1]?.body)).firmware_ref).toBe(selected)
    expect(JSON.parse(String(fetch.mock.calls[1][1]?.body)).firmware_ref).toBe(selected)
    engine.$destroy()
    vi.restoreAllMocks()
  })
})
