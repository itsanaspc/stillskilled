import { spawnSync } from 'node:child_process'
import { basename, dirname, resolve } from 'node:path'
import { expect, test, type Page } from '@playwright/test'
import { fillRegistration, signOut } from './helpers'

async function register(page: Page, email: string) {
  await page.goto('/register')
  await fillRegistration(page, email)
  await expect(page.getByRole('heading', { name: 'Personal overview' })).toBeVisible()
}

async function trackPython(page: Page) {
  await page.getByRole('link', { name: 'My Skills', exact: true }).click()
  await page.getByRole('button', { name: 'Add skill', exact: true }).click()
  const dialog = page.getByRole('dialog', { name: 'Add skill' })
  await dialog.getByLabel('Search catalogue').fill('Python')
  await dialog.getByRole('radio', { name: /^Python/ }).check()
  await dialog.getByRole('button', { name: 'Track skill' }).click()
  await expect(page.getByRole('link', { name: 'Python', exact: true })).toBeVisible()
}

async function startPython(page: Page) {
  await page.getByRole('link', { name: 'Assessments', exact: true }).click()
  await page.getByRole('combobox', { name: 'Assessment skill' }).selectOption({ label: 'Python' })
  await page.getByRole('combobox', { name: 'Assessment difficulty' }).selectOption('beginner')
  const card = page.getByRole('article').filter({ has: page.getByRole('heading', { name: 'Python data review', exact: true }) })
  await card.getByRole('link', { name: 'View assessment' }).click()
  await page.getByRole('button', { name: 'Start assessment' }).click()
  await expect(page.getByRole('heading', { name: 'Question 1 of 3' })).toBeVisible()
}

test('completes a live assessment and exposes the persisted result, evidence and reassessment date', async ({ page }) => {
  await register(page, 'phase4-assessment@example.com')
  await trackPython(page)
  await startPython(page)
  await expect(page.getByRole('timer', { name: 'Time remaining' })).toBeVisible()
  await page.getByRole('radio', { name: '[4, 6]', exact: true }).check()
  await page.getByRole('button', { name: 'Save answer', exact: true }).click()
  await expect(page.getByText('Responses saved.')).toBeVisible()
  await page.reload()
  await expect(page.getByRole('radio', { name: '[4, 6]', exact: true })).toBeChecked()
  await page.getByRole('button', { name: 'Next question' }).click()
  await page.getByLabel('Short answer').fill('None')
  await page.getByRole('button', { name: 'Next question' }).click()
  await page.getByRole('radio', { name: 'Use len(rows) for the count' }).check()
  await page.getByRole('button', { name: 'Submit assessment', exact: true }).click()
  await page.getByRole('button', { name: 'Confirm submission' }).click()
  await expect(page.getByRole('heading', { name: 'Assessment results' })).toBeVisible()
  await expect(page.getByText('100%', { exact: true })).toBeVisible()
  await expect(page.getByText('Passed · 3 of 3 marks')).toBeVisible()
  const resultPath = new URL(page.url()).pathname
  await page.reload()
  await expect(page.getByText('100%', { exact: true })).toBeVisible()
  await page.getByRole('link', { name: 'Assessment history', exact: true }).click()
  await expect(page.getByRole('link', { name: 'View result' })).toBeVisible()
  await page.getByRole('link', { name: 'Overview', exact: true }).click()
  await expect(page.getByText('1 completed assessments · 0 active skills not yet assessed')).toBeVisible()
  await page.getByRole('link', { name: 'Manage schedule' }).click()
  await page.getByRole('combobox', { name: 'Reassessment skill' }).selectOption({ label: 'Python' })
  await page.getByRole('combobox', { name: 'Preferred interval' }).selectOption('60')
  await page.getByRole('button', { name: 'Save schedule' }).click()
  await expect(page.getByText(/Due .* Every 60 days/)).toBeVisible()
  await page.getByRole('link', { name: 'Competency Passport', exact: true }).click()
  await page.getByRole('button', { name: 'Evidence for Python' }).click()
  await expect(page.getByRole('link', { name: 'Python data review · 100%' })).toBeVisible()

  await signOut(page)
  await register(page, 'phase4-isolation@example.com')
  await page.goto(resultPath)
  await expect(page.getByRole('alert')).toContainText('not found')
})

test('renders the server-expired state and rejects a late submission', async ({ page }) => {
  await register(page, 'phase4-expired@example.com')
  await trackPython(page)
  await startPython(page)
  const attempt = new URL(page.url()).pathname.split('/').at(-1)
  expect(attempt).toMatch(/^\d+$/)

  const database = resolve(process.env.SKILLEXPIRY_TEST_DB ?? '')
  expect(dirname(dirname(database))).toBe(resolve('.qa'))
  expect(basename(dirname(database))).toMatch(/^browser-/)
  expect(basename(database)).toBe('accounts.sqlite3')
  const python = process.env.SKILLEXPIRY_TEST_PYTHON || 'python'
  const expire = spawnSync(python, ['-c', [
    'import sqlite3, sys',
    'from datetime import datetime, timedelta, UTC',
    'now = datetime.now(UTC).replace(tzinfo=None)',
    'with sqlite3.connect(sys.argv[1]) as connection:',
    '    rows = connection.execute("UPDATE assessments_assessmentattempt SET started_at = ?, expires_at = ? WHERE id = ?", ((now-timedelta(minutes=9)).isoformat(sep=" "), (now-timedelta(minutes=1)).isoformat(sep=" "), sys.argv[2])).rowcount',
    '    assert rows == 1',
  ].join('\n'), database, attempt!], { encoding: 'utf8' })
  expect(expire.status, expire.stderr).toBe(0)

  await page.reload()
  await expect(page.getByText('Attempt expired', { exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Submit assessment' })).toHaveCount(0)
  const token = await (await page.request.get('/api/v1/auth/csrf/')).json()
  const response = await page.request.post('/api/v1/me/assessment-attempts/' + attempt + '/submit/', {
    data: {}, headers: { 'X-CSRFToken': token.csrf_token },
  })
  expect(response.status()).toBe(409)
  expect((await response.json()).code).toBe('attempt_expired')
})
