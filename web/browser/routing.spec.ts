import { expect, test } from '@playwright/test'

test('routed device pages and workflows fit without overlays', async ({ page }, testInfo) => {
  const errors: string[] = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto('/?demo=1#/devices')
  await expect(page.locator('.device-row').first()).toBeVisible()
  for (const path of ['devices', 'devices/mcu/overview', 'devices/mcu/hardware', 'devices/mcu/connection', 'devices/mcu/firmware', 'devices/mcu/logs', 'devices/mcu/advanced', 'add-device', 'activity', 'klipper', 'history', 'profiles', 'review/update']) {
    await page.evaluate(path => { location.hash = '#/' + path }, path)
    await expect.poll(() => page.evaluate(() => location.hash)).toBe('#/' + path)
    if (path === 'add-device') await expect(page.getByRole('textbox', { name: 'Manufacturer', exact: true })).toBeVisible()
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1)).toBe(true)
    await expect(page.locator('.v-dialog')).toHaveCount(0)
    await page.screenshot({ path: testInfo.outputPath(path.replaceAll('/', '-') + '.png'), animations: 'disabled' })
  }
  expect(errors).toEqual([])
})

test('Devices is the default and removed pages redirect without stale menu links', async ({ page }) => {
  for (const hash of ['', '#/overview', '#/settings']) {
    await page.goto('/?demo=1' + hash)
    await expect(page).toHaveURL(/#\/devices$/)
    await expect(page.locator('.device-row').first()).toBeVisible()
    await expect(page.locator('nav a[href="#/overview"], nav a[href="#/settings"]')).toHaveCount(0)
    await expect(page.locator('.inventory-actions').getByRole('button', { name: 'History', exact: true })).toHaveCount(0)
  }
})

test('invalid device links never select another MCU and browser history works', async ({ page }) => {
  await page.goto('/?demo=1#/devices/not-a-device/hardware')
  await expect(page.getByText('No other device has been selected in its place.', { exact: false })).toBeVisible()
  await page.getByRole('link', { name: 'Back to devices', exact: true }).click()
  await expect(page.locator('.device-row').first()).toBeVisible()
  await page.locator('.device-row').first().click()
  await expect(page.locator('.device-tabs')).toBeVisible()
  await page.goBack()
  await expect(page.locator('.device-row').first()).toBeVisible()
  await page.goForward()
  await expect(page.locator('.device-tabs')).toBeVisible()
  await page.reload()
  await expect(page.locator('.device-tabs')).toBeVisible()
})

test('review deep links and refresh never restore an executable action', async ({ page }) => {
  const writes: string[] = []
  page.on('request', request => { if (request.method() !== 'GET' && request.url().includes('/machine/')) writes.push(request.url()) })
  await page.goto('/?demo=1#/review/update')
  await expect(page.getByText('No action has been started.', { exact: false })).toBeVisible()
  await page.reload()
  await expect(page.getByText('No action has been started.', { exact: false })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Update', exact: true })).toHaveCount(0)
  expect(writes).toEqual([])
})

test('device links work below the installed server prefix', async ({ page }) => {
  await page.route('**/server/mcu-update-manager/**', async route => {
    const url = new URL(route.request().url()); url.pathname = url.pathname.replace('/server/mcu-update-manager/', '/')
    await route.fulfill({ response: await page.request.get(url.toString()) })
  })
  await page.goto('/server/mcu-update-manager/?demo=1#/devices/mcu/connection')
  await expect(page.locator('.connection-snippet')).toContainText('canbus_uuid:')
  await page.getByRole('link', { name: 'Back to devices', exact: true }).click()
  await expect(page.locator('.device-row').first()).toBeVisible()
  await expect(page).toHaveURL(/\/server\/mcu-update-manager\/\?demo=1#\/devices$/)
})
