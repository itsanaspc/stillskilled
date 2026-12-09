import { spawnSync } from 'node:child_process'
import { basename, dirname, resolve } from 'node:path'
import { expect, test, type Page } from '@playwright/test'
import { fillRegistration } from './helpers'

async function theme(page: Page, desired: 'light' | 'dark') {
  const root = page.locator('html')
  if (await root.getAttribute('data-theme') !== desired) {
    await page.getByRole('button', { name: 'Switch to ' + desired + ' theme' }).click()
  }
  await expect(root).toHaveAttribute('data-theme', desired)
}

async function fits(page: Page) {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth)
  expect(overflow).toBe(false)
}

test('starts, resumes and completes an adaptive assessment across desktop and mobile', async ({ page }, testInfo) => {
  test.setTimeout(75_000)
  await page.goto('/register')
  await fillRegistration(page, 'phase65-adaptive@example.com')
  await expect(page.getByRole('heading', { name: 'Personal overview' })).toBeVisible()

  await page.getByRole('link', { name: 'My Skills', exact: true }).click()
  await page.getByRole('button', { name: 'Add skill', exact: true }).click()
  const dialog = page.getByRole('dialog', { name: 'Add skill' })
  await dialog.getByLabel('Search catalogue').fill('Python')
  await dialog.getByRole('radio', { name: /^Python/ }).check()
  await dialog.getByRole('button', { name: 'Track skill' }).click()
  await expect(page.getByRole('link', { name: 'Python', exact: true })).toBeVisible()

  await page.goto('/assessments')
  await expect(page.getByRole('link', { name: 'Standard Assessment', exact: true })).toHaveAttribute('aria-current', 'page')
  await page.getByRole('link', { name: 'Adaptive Assessment', exact: true }).click()
  await page.getByLabel('Starting difficulty').selectOption('intermediate')
  await theme(page, 'light')
  await page.screenshot({ path: testInfo.outputPath('desktop-mode.png'), animations: 'disabled' })
  await page.getByRole('button', { name: 'Start adaptive assessment' }).click()
  await expect(page.getByRole('heading', { name: 'Question 1 of up to 12' })).toBeVisible()
  const run = new URL(page.url()).pathname
  await expect(page.getByRole('timer', { name: 'Time remaining' })).toBeVisible()
  const firstQuestion = await page.locator('.assessment-prompt').textContent()
  await page.reload()
  await expect(page.locator('.assessment-prompt')).toHaveText(firstQuestion ?? '')
  await page.screenshot({ path: testInfo.outputPath('desktop-question.png'), animations: 'disabled' })
  await fits(page)

  await theme(page, 'dark')
  await page.setViewportSize({ width: 768, height: 1024 })
  await fits(page)
  await page.setViewportSize({ width: 390, height: 844 })
  await fits(page)
  await page.screenshot({ path: testInfo.outputPath('mobile-question.png'), animations: 'disabled' })

  const submit = page.getByRole('button', { name: 'Submit and continue' })
  for (let index = 1; index <= 8; index++) {
    await expect(page.getByRole('heading', { name: 'Question ' + index + ' of up to 12', exact: true })).toBeVisible()
    const input = page.getByLabel('Short answer')
    if (await input.count()) await input.fill('Sample answer')
    else {
      const fieldset = page.locator('.adaptive-workspace fieldset')
      await fieldset.locator('input[type="radio"], input[type="checkbox"]').first().check()
    }
    await submit.click()
  }
  await expect(page.getByRole('heading', { name: 'Python adaptive result' })).toBeVisible()
  await expect(page.getByText('8 of 8', { exact: true })).toBeVisible()
  await expect(page.getByText(/The observed percentage describes the questions assigned/)).toBeVisible()
  await fits(page)
  await page.screenshot({ path: testInfo.outputPath('mobile-result.png'), fullPage: true, animations: 'disabled' })
  await page.goto(run)
  await expect(page.getByRole('heading', { name: 'Python adaptive result' })).toBeVisible()
  await page.setViewportSize({ width: 1440, height: 1000 })
  await theme(page, 'light')
  await page.screenshot({ path: testInfo.outputPath('desktop-result.png'), animations: 'disabled' })
  await page.getByRole('link', { name: 'Adaptive assessment history', exact: true }).click()
  await expect(page.getByRole('link', { name: 'View adaptive result' })).toBeVisible()
  await page.goto('/analytics')
  await expect(page.getByRole('heading', { name: 'Adaptive assessments', exact: true })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Adaptive history', exact: true })).toBeVisible()

  await page.goto('/assessments?mode=adaptive')
  await page.getByRole('button', { name: 'Start adaptive assessment' }).click()
  await expect(page.getByRole('heading', { name: 'Question 1 of up to 12' })).toBeVisible()
  await page.getByRole('button', { name: 'End assessment early' }).click()
  await page.getByRole('button', { name: 'End and view result' }).click()
  await expect(page.getByText(/Incomplete · You ended the assessment early/)).toBeVisible()

  await page.goto('/assessments?mode=adaptive')
  await page.getByRole('button', { name: 'Start adaptive assessment' }).click()
  await expect(page.getByRole('heading', { name: 'Question 1 of up to 12' })).toBeVisible()
  const attemptId = new URL(page.url()).pathname.split('/').at(-1)
  expect(attemptId).toMatch(/^\d+$/)
  const database = resolve(process.env.SKILLEXPIRY_TEST_DB ?? '')
  expect(dirname(dirname(database))).toBe(resolve('.qa'))
  expect(basename(dirname(database))).toMatch(/^browser-/)
  expect(basename(database)).toBe('accounts.sqlite3')
  const python = process.env.SKILLEXPIRY_TEST_PYTHON || 'python'
  const expired = spawnSync(python, ['-c', [
    'import sqlite3, sys',
    'from datetime import datetime, timedelta, UTC',
    'now = datetime.now(UTC).replace(tzinfo=None)',
    'with sqlite3.connect(sys.argv[1]) as connection:',
    '    updated = connection.execute("UPDATE assessments_adaptiveattempt SET started_at = ?, expires_at = ? WHERE id = ?", ((now-timedelta(minutes=21)).isoformat(sep=" "), (now-timedelta(minutes=1)).isoformat(sep=" "), sys.argv[2])).rowcount',
    '    assert updated == 1',
  ].join('\n'), database, attemptId!], { encoding: 'utf8' })
  expect(expired.status, expired.stderr).toBe(0)
  await page.reload()
  await expect(page.getByText(/Expired · Time ran out/)).toBeVisible()
  await expect(submit).toHaveCount(0)
})
