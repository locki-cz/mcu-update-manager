import { expect, test, type Page } from '@playwright/test'

async function seed(page: Page, name: string, running = false) {
  await page.goto('/?demo=1#/devices')
  await page.locator('.device-row').first().waitFor()
  await page.evaluate(async ({ name, running }) => {
    type VM = { $root: VM; $children: VM[]; $options: { name?: string }; [key: string]: any }
    const root = (document.querySelector('.v-application') as HTMLElement & { __vue__?: VM }).__vue__?.$root
    function find(vm: VM): VM | undefined { if (vm.$options.name === 'FirmwareController') return vm; for (const child of vm.$children) { const result = find(child); if (result) return result } }
    const core = root && find(root)
    if (!core) throw new Error('Firmware controller missing')
    core.reviewMessage = Array.from({ length: 60 }, (_, i) => `Setting ${i}: ${'0123456789abcdef'.repeat(4)}`).join('\n')
    core.singleUpdateDeviceName = 'ebb'; core.singleUpdateTarget = 'v2026.12.00-0-g122c70c8'
    core.singleUpdateProfileName = 'BigTreeTech EBB36 Gen2'
    core.singleUpdateSettings = Array.from({ length: 60 }, (_, i) => ({ label: `Setting ${i}`, value: 'Confirmed hardware value' }))
    core.pendingUpdateNames = Array.from({ length: 80 }, (_, i) => `mcu_${i}`)
    core.operationBuildLog = Array.from({ length: 100 }, (_, i) => `Build output line ${i}`).join('\n')
    core.operationRunning = running; core.busy = running
    if (name === 'setupOpen') { core.wizardVendor = 'BigTreeTech'; core.wizardProfileId = 'mcu'; core.wizardTarget = 'katapult:usb' }
    core[name] = true
    await core.$nextTick()
    if (name === 'setupOpen') core.wizardStage = 3
  }, { name, running })
  await expect(page.locator('main [data-workflow-body]')).toBeVisible()
  await expect(page.locator('.v-dialog')).toHaveCount(0)
}

for (const running of [true, false]) test(`operation has a single output while ${running ? 'running' : 'finished'}`, async ({ page }) => {
  await seed(page, 'operationOpen', running)
  await expect(page.locator('main pre')).toHaveCount(1)
  await expect(page.locator('main pre')).toContainText('Build output line 99')
  await page.getByRole('button', { name: running ? 'Hide' : 'Close', exact: true }).click()
  await expect(page.locator('main pre')).toHaveCount(0)
  await page.evaluate(() => { location.hash = '#/activity' })
  await expect(page.locator('main pre')).toHaveCount(1)
  await expect.poll(() => page.locator('main pre').evaluate(element => element.scrollHeight - element.clientHeight - element.scrollTop)).toBeLessThanOrEqual(1)
})

test('long confirmation remains readable and abort never queues a write', async ({ page }, testInfo) => {
  const mutations: string[] = []
  page.on('request', request => { if (request.method() !== 'GET' && request.url().includes('/machine/')) mutations.push(request.url()) })
  await seed(page, 'reviewOpen')
  const proceed = page.getByRole('button', { name: 'Continue', exact: true })
  await expect(proceed).toBeDisabled()
  await page.getByText('I understand the risks', { exact: true }).click()
  await expect(page.getByRole('checkbox', { name: 'I understand the risks', exact: true })).toBeChecked()
  await expect(proceed).toBeEnabled()
  await page.screenshot({ path: testInfo.outputPath('confirmation-page.png'), fullPage: true })
  await page.getByRole('button', { name: 'Abort', exact: true }).click()
  await expect(page).toHaveURL(/#\/devices$/)
  expect(mutations).toEqual([])
})

for (const [name, cancel] of [['updateReviewOpen', 'Abort'], ['bulkReviewOpen', 'Abort'], ['operationOpen', 'Close'], ['setupOpen', 'Cancel setup'], ['profileEditorOpen', 'Cancel']]) {
  test(`${name} has reachable actions without horizontal overflow`, async ({ page }, testInfo) => {
    await seed(page, name)
    if (name === 'setupOpen') { await expect(page.locator('main')).toContainText('Klipper / Kalico settings (for the next step)'); await expect(page.locator('main')).toContainText('PD0/PD1') }
    const button = page.getByRole('button', { name: cancel, exact: true }); await button.scrollIntoViewIfNeeded(); await expect(button).toBeInViewport()
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1)).toBe(true)
    await page.screenshot({ path: testInfo.outputPath('workflow-page.png'), animations: 'disabled' })
    await button.click()
    await expect(page).not.toHaveURL(/#\/(review|add-device|profiles\/new)/)
  })
}

test('Back invalidates a prepared legacy review and Forward cannot replay it', async ({ page }) => {
  await seed(page, 'updateReviewOpen')
  await page.getByRole('checkbox').check({ force: true })
  await page.goBack()
  await expect(page).toHaveURL(/#\/devices$/)
  await page.goForward()
  await expect(page.getByText('No action has been started.', { exact: false })).toBeVisible()
  await expect(page.getByRole('checkbox')).toHaveCount(0)
})

test('setup choices survive refresh but hardware acknowledgement does not', async ({ page }) => {
  await seed(page, 'setupOpen')
  await page.getByRole('checkbox', { name: 'I verified the board revision, processor, connection and firmware settings' }).check({ force: true })
  await expect.poll(() => page.evaluate(() => JSON.parse(sessionStorage.getItem('mcu-manager-setup:') || '{}').profileId)).toBe('mcu')
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Connect and detect the board', exact: true })).toBeVisible()
  await expect(page.getByRole('checkbox', { name: 'I verified the board revision, processor, connection and firmware settings' })).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Next', exact: true })).toBeDisabled()
  await page.getByRole('button', { name: 'Back', exact: true }).click()
  await page.getByRole('button', { name: 'Back', exact: true }).click()
  await expect(page.getByRole('textbox', { name: 'Board and revision', exact: true })).toHaveValue(/Manta/)
})
