import { expect, test, type Page } from '@playwright/test'
import { fillRegistration } from './helpers'

async function register(page: Page, email: string) {
  await page.goto('/register')
  await fillRegistration(page, email)
  await expect(page.getByRole('heading', { name: 'Personal overview' })).toBeVisible()
}

test('filters the expanded assessment catalogue and shows safe form metadata', async ({ page }) => {
  for (const path of ['/backend/assessments/bank/phase61.txt', '/%2Eresearch-exports/private/features.csv']) {
    expect((await page.request.get(path)).status()).toBe(403)
  }
  await register(page, 'phase61-bank@example.com')
  await page.getByRole('link', { name: 'Assessments', exact: true }).click()
  await page.getByRole('combobox', { name: 'Assessment subject' }).selectOption('Python')
  await page.getByRole('combobox', { name: 'Assessment difficulty' }).selectOption('beginner')
  await page.getByRole('combobox', { name: 'Assessment topic' }).selectOption('Sequences')
  const forms = page.locator('article').filter({ hasText: /Python · Beginner · Form/ })
  await expect(forms).toHaveCount(2)
  await expect(forms.first()).toContainText('2 questions')
  await forms.first().getByRole('link', { name: 'View assessment' }).click()
  await expect(page.getByRole('heading', { name: 'Learning objectives' })).toBeVisible()
  await expect(page.getByText('Read slice boundaries', { exact: true })).toBeVisible()
  await expect(page.getByText(/scores have not been validated as interchangeable/)).toBeVisible()
  await expect(page.getByRole('link', { name: 'Track this skill to start' })).toBeVisible()
})

test('research participation is opt-in, persists, and can be withdrawn', async ({ page }) => {
  await register(page, 'phase61-consent@example.com')
  await page.getByRole('link', { name: 'Profile settings' }).click()
  await expect(page.getByText('Not participating', { exact: true })).toBeVisible()
  const optIn = page.getByRole('button', { name: 'Opt in to research' })
  await expect(optIn).toBeDisabled()
  await page.getByRole('checkbox', { name: 'I agree to the research use described above.' }).check()
  await optIn.click()
  await expect(page.getByText('Research participation enabled.')).toBeVisible()
  await page.reload()
  await expect(page.getByText('Participating', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Withdraw research consent' }).click()
  await page.getByRole('dialog', { name: 'Withdraw research consent?' })
    .getByRole('button', { name: 'Withdraw consent', exact: true }).click()
  await expect(page.getByText('Research participation withdrawn.')).toBeVisible()
  await expect(page.getByText('Not participating', { exact: true })).toBeVisible()
  const outcome = await page.request.get('/api/v1/me/research-consent/')
  expect((await outcome.json()).participating).toBe(false)
  await page.getByRole('link', { name: 'My Skills', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'My Skills' })).toBeVisible()
})
