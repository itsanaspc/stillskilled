import { expect, test, type Page } from '@playwright/test'
import { fillRegistration } from './helpers'

async function theme(page: Page, desired: 'light' | 'dark') {
  const root = page.locator('html')
  if (await root.getAttribute('data-theme') !== desired) {
    await page.getByRole('button', { name: 'Switch to ' + desired + ' theme' }).click()
  }
  await expect(root).toHaveAttribute('data-theme', desired)
}

async function fit(page: Page) {
  await expect(page.getByRole('textbox', { name: 'Message', exact: true })).toBeInViewport()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
}

test('uses grounded rule-based Recalla, privacy, history and safe practice on all screen sizes', async ({ page }, testInfo) => {
  test.setTimeout(65_000)
  await page.goto('/register')
  await fillRegistration(page, 'phase66-recalla@example.invalid')
  await expect(page.getByRole('heading', { name: 'Personal overview' })).toBeVisible()
  await page.getByRole('link', { name: 'My Skills', exact: true }).click()
  await page.getByRole('button', { name: 'Add skill', exact: true }).click()
  const picker = page.getByRole('dialog', { name: 'Add skill' })
  await picker.getByLabel('Search catalogue').fill('Python')
  await picker.getByRole('radio', { name: /^Python/ }).check()
  await picker.getByRole('button', { name: 'Track skill' }).click()
  await expect(page.getByRole('link', { name: 'Python', exact: true })).toBeVisible()

  await page.getByRole('button', { name: 'Ask Recalla', exact: true }).click()
  await page.getByRole('button', { name: 'Expand to full-screen' }).click()
  await expect(page.getByRole('heading', { name: 'What will you recall today?' })).toBeVisible()
  await expect(page.locator('.recalla-suggestions button')).toHaveCount(6)
  await page.setViewportSize({ width: 1440, height: 1000 })
  await theme(page, 'light')
  await fit(page)
  await page.screenshot({ path: testInfo.outputPath('desktop-light.png'), animations: 'disabled' })
  await theme(page, 'dark')
  await page.screenshot({ path: testInfo.outputPath('desktop-dark.png'), animations: 'disabled' })
  await page.setViewportSize({ width: 768, height: 1000 })
  await fit(page)
  await page.setViewportSize({ width: 390, height: 844 })
  await fit(page)
  await page.screenshot({ path: testInfo.outputPath('mobile-dark.png'), animations: 'disabled' })
  await theme(page, 'light')
  await page.screenshot({ path: testInfo.outputPath('mobile-light.png'), animations: 'disabled' })

  await page.getByRole('button', { name: 'AI privacy' }).click()
  const privacy = page.getByRole('dialog', { name: 'Recalla AI privacy' })
  await expect(privacy.getByLabel('Allow Google Gemini')).not.toBeChecked()
  await privacy.getByLabel('Allow Google Gemini').check()
  await privacy.getByRole('button', { name: 'Save AI privacy settings' }).click()
  await expect(page.getByText('AI privacy settings saved.')).toBeVisible()

  await page.getByRole('combobox', { name: 'Skill', exact: true }).selectOption({ label: 'Python' }, { timeout: 5000 })
  await page.getByRole('button', { name: 'Challenge me' }).click()
  await page.getByRole('button', { name: 'Send', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Informal practice' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Give me an informal active recall exercise.' })).toBeVisible()
  await expect(page.getByText('Rule-based guidance', { exact: true })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Suggested explanation' })).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Reveal explanation' })).toBeDisabled()
  await page.getByLabel('Try an answer').fill('Filter the list to keep the positive values.')
  await page.getByRole('button', { name: 'Reveal explanation' }).click()
  await expect(page.getByRole('heading', { name: 'Suggested explanation' })).toBeVisible()
  await page.screenshot({ path: testInfo.outputPath('mobile-conversation-light.png'), animations: 'disabled' })
  await page.setViewportSize({ width: 1440, height: 1000 })
  await theme(page, 'dark')
  await page.screenshot({ path: testInfo.outputPath('desktop-conversation-dark.png'), animations: 'disabled' })
  await page.setViewportSize({ width: 390, height: 844 })
  const chatUrl = page.url()

  await page.getByRole('button', { name: 'Rename conversation' }).click()
  await page.getByLabel('Conversation name').fill('Python recall session')
  await page.getByRole('button', { name: 'Save name' }).click()
  await page.getByRole('button', { name: 'History', exact: true }).click()
  await expect(page.getByRole('navigation', { name: 'Conversation history' }).getByRole('button', { name: 'Python recall session' })).toBeVisible()
  await page.getByRole('button', { name: 'New conversation' }).click()
  await expect(page.getByRole('heading', { name: 'What will you recall today?' })).toBeVisible()
  await page.goto(chatUrl)
  await expect(page.getByRole('heading', { name: 'Suggested explanation' })).toBeVisible()

  const mockMarkup = '<img src="bad" onerror="alert(1)"> [unsafe](javascript:alert(1))'
  await page.route(/\/api\/v1\/me\/recalla\/conversations\/[^/]+\/messages\/$/, async (route) => {
    await route.fulfill({ json: {
      id: 'mock', request_id: 'fixture', status: 'ready', text: 'Show safe formatted text.', intent: 'explain',
      personal_context: false, user_skill: null, created_at: new Date().toISOString(), answered_at: new Date().toISOString(),
      reply: { text: mockMarkup, mode: 'cloud', provider: 'gemini', facts: [], references: [] },
    } })
  })
  await page.getByRole('textbox', { name: 'Message', exact: true }).fill('Show safe formatted text.')
  await page.getByRole('button', { name: 'Send', exact: true }).click()
  await expect(page.getByText(mockMarkup, { exact: true })).toBeVisible()
  await expect(page.locator('.recalla-message-text img')).toHaveCount(0)
  await expect(page.locator('.recalla-message-text a')).toHaveCount(0)

  await page.getByRole('button', { name: 'Delete conversation' }).click()
  await page.getByRole('dialog', { name: 'Delete conversation?' }).getByRole('button', { name: 'Delete conversation' }).click()
  await expect(page.getByRole('heading', { name: 'What will you recall today?' })).toBeVisible()
  await page.goto(chatUrl)
  await expect(page.getByRole('alert')).toContainText('not found')
})
