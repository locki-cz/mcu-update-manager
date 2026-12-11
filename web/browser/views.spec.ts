import { expect, test, type Page } from '@playwright/test'
async function navigate(page: Page, path: string) { await page.evaluate(path => { location.hash = '#/' + path }, path) }
async function fits(page: Page) {
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1)).toBe(true)
  expect(await page.locator('img').evaluateAll(images => images.every(image => image.complete && image.naturalWidth > 0))).toBe(true)
}
test('all pages fit in dark and light themes', async ({ page }, testInfo) => {
  const errors: string[] = []; page.on('pageerror', error => errors.push(error.message))
  await page.goto('/?demo=1#/devices'); await page.locator('.device-row').first().waitFor()
  for (const theme of ['dark', 'light']) {
    if (theme === 'light') { await page.getByRole('button', { name: 'Toggle dark theme', exact: true }).click(); await expect(page.locator('.v-application')).toHaveClass(/theme--light/) }
    for (const [path, selector] of [['devices', '.device-row'], ['klipper', '.revision-row'], ['history', '.timeline-event'], ['profiles', '.profile-list > button']]) {
      await navigate(page, path); await expect(page.locator(selector).first()).toBeVisible(); await fits(page)
      await page.screenshot({ path: testInfo.outputPath(`${path}-${theme}.png`), animations: 'disabled' }); await expect(page.locator('.v-dialog')).toHaveCount(0)
    }
  }
  expect(errors).toEqual([])
})
test('commit selection, comparison, search and version tabs stay readable', async ({ page }) => {
  await page.goto('/?demo=1#/klipper'); await page.locator('.revision-row').nth(1).click()
  await expect(page.locator('.commit-comparison')).toBeVisible(); await fits(page)
  await expect(page.getByRole('button', { name: 'Review version change' })).toBeDisabled()
  await page.getByRole('textbox', { name: 'Search versions or changes', exact: true }).fill('temperature'); await expect(page.locator('.revision-row')).toHaveCount(1)
  await page.getByRole('textbox', { name: 'Search versions or changes', exact: true }).fill('')
  for (const tab of ['Releases', 'Branches', 'Recent commits']) { await page.getByRole('tab', { name: tab, exact: true }).click(); await expect(page.locator('.revision-row').first()).toBeVisible(); await fits(page) }
})
test('Cartographer hardware review uses a vendor profile', async ({ page }, testInfo) => {
  await page.goto('/?demo=1#/devices/cartographer/hardware')
  await expect(page.getByText('Cartographer uses vendor firmware', { exact: false })).toBeVisible()
  await expect(page.getByText('Not a local Klipper build', { exact: false })).toHaveCount(0)
  await expect(page.getByText('Customize', { exact: true })).toHaveCount(0)
  await expect(page.getByRole('textbox', { name: 'Cartographer hardware revision', exact: true })).toBeVisible()
  await page.evaluate(() => {
    type VM = { $root: VM; $children: VM[]; $forceUpdate(): void; $options: { name?: string }; workspace?: { hardwareChecked: boolean } }
    const root = (document.querySelector('.v-application') as HTMLElement & { __vue__?: VM }).__vue__?.$root
    const queue = root ? [root] : []
    while (queue.length) {
      const current = queue.shift()!
      if (current.$options.name === 'DeviceHardwareView' && current.workspace) {
        // Enable local form interaction only; the demo transport still rejects every write.
        Object.defineProperty(current.workspace, 'blocked', { get: () => false })
        current.$forceUpdate()
        break
      }
      queue.push(...current.$children)
    }
  })
  const revision = page.getByRole('textbox', { name: 'Cartographer hardware revision', exact: true })
  await revision.click()
  for (const label of ['V2', 'V3', 'V4 / V4.0', 'V4.1', 'V4.2']) await expect(page.getByRole('option', { name: label, exact: true })).toBeVisible()
  await page.getByRole('option', { name: 'V4.1', exact: true }).click()
  const acknowledgement = page.getByRole('checkbox', { name: 'I checked the Cartographer model and USB / CAN connection.' })
  await page.getByText('I checked the Cartographer model and USB / CAN connection.', { exact: true }).click()
  await expect(acknowledgement).toBeChecked()
  await revision.click()
  await page.getByRole('option', { name: 'V4.2', exact: true }).click()
  await expect(acknowledgement).not.toBeChecked()
  await expect(page.getByRole('option', { name: 'V4.2', exact: true })).not.toBeVisible()
  await page.screenshot({ path: testInfo.outputPath('cartographer-hardware.png'), fullPage: true, animations: 'disabled' })
  await expect(page.getByRole('checkbox', { name: 'I checked the Cartographer model and USB / CAN connection.' })).toBeVisible(); await fits(page)
})
for (const tab of ['hardware', 'connection', 'logs']) test(`device ${tab} is a normal page`, async ({ page }) => {
  await page.goto(`/?demo=1#/devices/mcu/${tab}`); await expect(page.locator('.device-tabs')).toBeVisible(); await fits(page)
  await expect(page.locator('.v-dialog')).toHaveCount(0); await page.getByRole('link', { name: 'Back to devices', exact: true }).click(); await expect(page.locator('.device-row').first()).toBeVisible()
})
