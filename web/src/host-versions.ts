export interface HostVersion { kind: string; value: string; label: string; ref?: string | null; version?: string; subject?: string; available?: boolean }
export interface RevisionChanges { count: number; commits: string[] }
export interface RevisionComparison { current: string; selected: string; removed: RevisionChanges; added: RevisionChanges }

export function versionTitle(option: HostVersion): string {
  if (option.version) return option.version
  const suffix = option.subject ? ' · ' + option.subject : ''
  return suffix && option.label.endsWith(suffix) ? option.label.slice(0, -suffix.length) : option.label
}

export function filterVersions(options: HostVersion[], tab: number, search: string): HostVersion[] {
  const kind = ['commit', 'tag', 'branch'][tab]
  const query = search.trim().toLowerCase()
  return options.filter(option => option.kind === kind && option.available !== false &&
    `${option.label} ${option.subject || ''} ${option.value}`.toLowerCase().includes(query))
}

export function commitLink(remote: string | undefined, sha: string | undefined): string | undefined {
  if (!remote || !sha || !/^[a-f0-9]{40}$/i.test(sha) || !/^https:\/\/github\.com\/[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+\/?$/.test(remote)) return
  return remote.replace(/\/$/, '').replace(/\.git$/, '') + '/commit/' + sha
}

export function comparisonResult(value: unknown): RevisionComparison {
  if (!value || typeof value !== 'object') throw new Error('Invalid revision comparison')
  const object = value as Record<string, unknown>
  if (typeof object.current !== 'string' || typeof object.selected !== 'string') throw new Error('Invalid revision identity')
  for (const key of ['removed', 'added']) {
    const changes = object[key] as RevisionChanges | undefined
    if (!changes || !Number.isSafeInteger(changes.count) || changes.count < 0 || !Array.isArray(changes.commits) || changes.commits.length > 100 || changes.commits.some(item => typeof item !== 'string')) throw new Error('Invalid revision changes')
  }
  return value as RevisionComparison
}
