import { spawnSync } from 'node:child_process'
import { basename, dirname, resolve } from 'node:path'
import { expect, test, type Page } from '@playwright/test'
import { fillRegistration, signOut } from './helpers'

async function register(page: Page, email: string) {
  await page.goto('/register')
  await fillRegistration(page, email)
  await expect(page.getByRole('heading', { name: 'Personal overview' })).toBeVisible()
}

async function addPython(page: Page) {
  await page.getByRole('link', { name: 'My Skills', exact: true }).click()
  await page.getByRole('button', { name: 'Add skill', exact: true }).click()
  const dialog = page.getByRole('dialog', { name: 'Add skill' })
  await dialog.getByLabel('Search catalogue').fill('Python')
  await dialog.getByRole('radio', { name: /^Python/ }).check()
  await dialog.getByRole('button', { name: 'Track skill' }).click()
  const skill = page.getByRole('link', { name: 'Python', exact: true })
  await expect(skill).toBeVisible()
  return (await skill.getAttribute('href'))!
}

test('shows retention loading and a meaningful new-account empty state', async ({ page }) => {
  let finish: () => void = () => undefined
  const gate = new Promise<void>((ready) => { finish = ready })
  await page.route('**/api/v1/me/retention/summary/', async (route) => {
    await gate
    await route.continue()
  })
  try {
    await register(page, 'phase5-empty@example.com')
    await expect(page.getByText('Loading retention priorities…')).toBeVisible()
  } finally {
    finish()
  }
  await expect(page.getByText('No active skills for retention insights')).toBeVisible()
})

test('keeps scored evidence separate from the estimate, persists snapshots, and isolates accounts', async ({ page }) => {
  test.slow()
  const email = 'phase5-evidence@example.com'
  await register(page, email)
  const detail = await addPython(page)
  await expect(page.getByText('Insufficient evidence', { exact: true })).toBeVisible()
  await page.goto(detail)
  await expect(page.getByText('Forecast unavailable', { exact: true })).toBeVisible()
  await page.getByRole('link', { name: 'View assessments', exact: true }).click()
  const card = page.getByRole('article').filter({ has: page.getByRole('heading', { name: 'Python data review', exact: true }) })
  await card.getByRole('link', { name: 'View assessment' }).click()
  await page.getByRole('button', { name: 'Start assessment' }).click()
  await page.getByRole('radio', { name: '[4, 6]', exact: true }).check()
  await page.getByRole('button', { name: 'Next question' }).click()
  await page.getByLabel('Short answer').fill('Incorrect')
  await page.getByRole('button', { name: 'Next question' }).click()
  await page.getByRole('radio', { name: 'Use len(rows) for the count' }).check()
  await page.getByRole('button', { name: 'Submit assessment', exact: true }).click()
  await page.getByRole('button', { name: 'Confirm submission' }).click()
  await expect(page.getByRole('heading', { name: 'Assessment results' })).toBeVisible()

  await page.goto(detail)
  await expect(page.getByRole('link', { name: '66.67% on Python data review' })).toBeVisible()
  await expect(page.getByText('100.00 / 100', { exact: true })).toBeVisible()
  await expect(page.getByText('Limited evidence', { exact: true })).toBeVisible()
  await expect(page.getByText('After 90 days', { exact: true })).toBeVisible()
  await expect(page.getByText('No retention snapshots yet')).toBeVisible()

  const database = resolve(process.env.SKILLEXPIRY_TEST_DB ?? '')
  expect(dirname(dirname(database))).toBe(resolve('.qa'))
  expect(basename(dirname(database))).toMatch(/^browser-/)
  expect(basename(database)).toBe('accounts.sqlite3')
  const account = await (await page.request.get('/api/v1/me/')).json()
  const refresh = spawnSync(process.env.SKILLEXPIRY_TEST_PYTHON || 'python', [
    'manage.py', 'refresh_retention', '--settings=config.settings.test', '--user', account.id,
  ], { cwd: resolve('backend'), encoding: 'utf8' })
  expect(refresh.status, refresh.stderr).toBe(0)
  expect(refresh.stdout).toContain('Created 1 retention snapshots')

  await page.reload()
  await expect(page.getByText('Config v1 · Saved estimate', { exact: true })).toBeVisible()
  await page.getByRole('link', { name: 'Competency Passport', exact: true }).click()
  await expect(page.getByText('Limited evidence', { exact: true })).toBeVisible()
  await page.getByRole('link', { name: 'Overview', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Retention priorities' })).toBeVisible()

  await signOut(page)
  await register(page, 'phase5-isolation@example.com')
  await expect(page.getByText('No active skills for retention insights')).toBeVisible()
  expect((await page.request.get('/api/v1/me' + detail + '/retention/history/')).status()).toBe(404)
})
