import { expect, test, type Page } from '@playwright/test'

async function navigate(page: Page, id: string) {
  const menu = page.getByRole('button', { name: 'Open navigation', exact: true })
  if (await menu.isVisible()) await menu.click()
  await page.locator(`nav a[href="#${id}"]`).click()
  if (await menu.isVisible()) {
    await expect.poll(async () => {
      const box = await page.locator('.navigation').boundingBox()
      return !!box && box.x + box.width <= 1
    }).toBe(true)
  }
}

async function fits(page: Page) {
  await expect.poll(() => page.evaluate(() =>
    document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1)).toBe(true)
  expect(await page.locator('img').evaluateAll(images => images.every(image => image.complete && image.naturalWidth > 0))).toBe(true)
}

test('all pages fit in dark and light themes', async ({ page }, testInfo) => {
  const errors: string[] = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto('/?demo=1')
  await page.locator('.device-row').first().waitFor()
  for (const theme of ['dark', 'light']) {
    if (theme === 'light') {
      await navigate(page, 'settings')
      await page.getByText('Dark theme', { exact: true }).click()
      await expect(page.locator('.v-application')).toHaveClass(/theme--light/)
    }
    for (const [id, selector] of [
      ['devices', '.device-row'], ['klipper', '.revision-row'], ['history', '.timeline-event'],
      ['profiles', '.profile-list > button'], ['settings', '.settings-details'],
    ]) {
      await navigate(page, id)
      await expect(page.locator(selector).first()).toBeVisible()
      await fits(page)
      await page.screenshot({ path: testInfo.outputPath(`${id}-${theme}.png`), animations: 'disabled' })
      await expect(page.getByText('Advanced', { exact: true })).toHaveCount(0)
    }
  }
  expect(errors).toEqual([])
})

test('commit selection, comparison, search and version tabs stay readable', async ({ page }) => {
  await page.goto('/?demo=1')
  await page.locator('.device-row').first().waitFor()
  await navigate(page, 'klipper')
  await page.locator('.revision-row').nth(1).click()
  await expect(page.locator('.commit-comparison')).toBeVisible()
  if (page.viewportSize()!.width > 1100) {
    expect((await page.locator('.host-version-inspector').boundingBox())!.width).toBeGreaterThanOrEqual(360)
    const revision = page.locator('.host-version-inspector .commit-sha')
    expect((await revision.boundingBox())!.width).toBeGreaterThan(300)
  }
  await fits(page)
  await expect(page.getByRole('button', { name: 'Review version change' })).toBeDisabled()
  await page.getByRole('textbox', { name: 'Search versions or changes', exact: true }).fill('temperature')
  await expect(page.locator('.revision-row')).toHaveCount(1)
  await page.getByRole('textbox', { name: 'Search versions or changes', exact: true }).fill('')
  for (const tab of ['Releases', 'Branches', 'Recent commits']) {
    await page.getByRole('tab', { name: tab, exact: true }).click()
    await expect(page.locator('.revision-row').first()).toBeVisible()
    await fits(page)
  }
})

test('Cartographer settings show a vendor profile instead of Klipper build requirements', async ({ page }, testInfo) => {
  await page.goto('/?demo=1')
  await page.locator('.device-row').filter({ hasText: 'cartographer' }).click()
  await page.locator('.inspector-shortcuts').getByRole('button', { name: 'Settings', exact: true }).click()
  const active = page.locator('.v-dialog--active')
  await expect(active).toContainText('Cartographer uses vendor firmware')
  await expect(active).not.toContainText('Not a local Klipper build')
  await expect(active.getByText('Customize', { exact: true })).toHaveCount(0)
  await expect(active.getByRole('checkbox', { name: 'I checked the Cartographer model and USB / CAN connection.' })).toBeVisible()
  await fits(page)
  await page.screenshot({ path: testInfo.outputPath('cartographer-settings.png'), animations: 'disabled' })
  await active.getByRole('button', { name: 'Cancel', exact: true }).click()
})

for (const [action, close] of [
  ['Settings', 'Cancel'], ['Connection', 'Close'], ['Logs', 'Close log'],
]) {
  test(`device ${action} dialog fits and closes`, async ({ page }) => {
    await page.goto('/?demo=1')
    await page.locator('.device-row').first().click()
    await page.locator('.inspector-shortcuts').getByRole('button', { name: action, exact: true }).click()
    const active = page.locator('.v-dialog--active')
    await expect(active).toHaveCount(1)
    const card = active.locator(':scope > .v-card')
    await expect(card).toBeVisible()
    await expect.poll(async () => {
      const box = await card.boundingBox()
      const viewport = page.viewportSize()!
      return !!box && box.width >= Math.min(280, viewport.width - 48) && box.x >= 0 && box.y >= 0 &&
        box.x + box.width <= viewport.width + 1 && box.y + box.height <= viewport.height + 1
    }).toBe(true)
    expect(await card.evaluate(element => element.scrollWidth <= element.clientWidth + 1)).toBe(true)
    await active.getByRole('button', { name: close, exact: true }).click()
    await expect(active).toHaveCount(0)
  })
}
