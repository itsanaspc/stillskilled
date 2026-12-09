import { expect, test, type Page } from '@playwright/test'
import { fillRegistration, signOut } from './helpers'

const launcher = (page: Page) => page.getByRole('button', { name: 'Ask Recalla', exact: true })
const assistant = (page: Page) => page.getByRole('dialog', { name: 'Recalla assistant' })
const message = (page: Page) => page.getByRole('textbox', { name: 'Message', exact: true })

async function register(page: Page, email: string) {
  await page.goto('/register')
  await expect(launcher(page)).toHaveCount(0)
  await fillRegistration(page, email)
  await expect(launcher(page)).toBeVisible()
}

async function theme(page: Page, desired: 'light' | 'dark') {
  if (await page.locator('html').getAttribute('data-theme') !== desired) {
    await page.getByRole('button', { name: 'Switch to ' + desired + ' theme' }).click()
  }
  await expect(page.locator('html')).toHaveAttribute('data-theme', desired)
}

test('keeps one floating conversation and draft across navigation and full-screen transitions', async ({ page }, testInfo) => {
  test.setTimeout(85_000)
  await page.setViewportSize({ width: 1440, height: 940 })
  await register(page, 'recalla661-owner@example.invalid')
  await expect(page.getByRole('link', { name: 'Recalla AI', exact: true })).toHaveCount(0)
  await launcher(page).focus()
  await expect(page.getByRole('tooltip', { name: 'Ask Recalla' })).toBeVisible()
  await page.keyboard.press('Enter')
  await expect(assistant(page)).toBeVisible()
  await expect(page.getByRole('button', { name: 'Close Recalla' })).toBeFocused()
  await page.keyboard.press('Escape')
  await expect(assistant(page)).toHaveCount(0)
  await expect(launcher(page)).toBeFocused()

  let creates = 0
  let sends = 0
  page.on('request', (request) => {
    if (request.method() !== 'POST') return
    const path = new URL(request.url()).pathname
    if (path === '/api/v1/me/recalla/conversations/') creates += 1
    if (path.endsWith('/messages/') && path.includes('/me/recalla/')) sends += 1
  })
  const contextual = page.getByRole('link', { name: 'Ask Recalla what to review' })
  await contextual.click()
  await expect(page.getByRole('combobox', { name: 'Focus' })).toHaveValue('review')
  await expect(message(page)).toHaveValue(/assessed topics/)
  await expect(page).toHaveURL(/\/dashboard$/)
  await page.keyboard.press('Escape')
  await expect(contextual).toBeFocused()
  await page.getByRole('link', { name: 'Learning Plan', exact: true }).click()
  await page.getByRole('link', { name: 'Explain my recommended activities' }).click()
  await expect(page.getByRole('combobox', { name: 'Focus' })).toHaveValue('plan')
  await expect(message(page)).toHaveValue('What should I study next?')
  expect(creates).toBe(0)
  expect(sends).toBe(0)

  for (const width of [360, 390, 768, 1024, 1440, 1920]) {
    await page.setViewportSize({ width, height: 900 })
    await expect(assistant(page)).toBeInViewport()
    await expect(message(page)).toBeInViewport()
    const bounds = await assistant(page).boundingBox()
    expect(bounds?.x ?? -1).toBeGreaterThanOrEqual(0)
    expect((bounds?.x ?? width) + (bounds?.width ?? 1)).toBeLessThanOrEqual(width)
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
  }
  await page.setViewportSize({ width: 1440, height: 940 })
  await theme(page, 'light')
  await page.mouse.move(0, 0)
  await page.screenshot({ path: testInfo.outputPath('floating-desktop-light.png'), animations: 'disabled' })
  await theme(page, 'dark')
  await page.screenshot({ path: testInfo.outputPath('floating-desktop-dark.png'), animations: 'disabled' })
  await page.setViewportSize({ width: 390, height: 844 })
  await page.screenshot({ path: testInfo.outputPath('floating-mobile-dark.png'), animations: 'disabled' })
  await theme(page, 'light')
  await page.screenshot({ path: testInfo.outputPath('floating-mobile-light.png'), animations: 'disabled' })
  await page.setViewportSize({ width: 360, height: 500 })
  await expect(message(page)).toBeInViewport()
  await page.setViewportSize({ width: 1440, height: 940 })

  await message(page).fill('Keep this request in flight while I minimize.')
  let release!: () => void
  const gate = new Promise<void>((resolve) => { release = resolve })
  const messagePath = /\/api\/v1\/me\/recalla\/conversations\/[^/]+\/messages\/$/
  await page.route(messagePath, async (route) => { await gate; await route.continue() })
  try {
    const request = page.waitForRequest((item) => item.method() === 'POST' && messagePath.test(item.url()))
    await page.getByRole('button', { name: 'Send', exact: true }).click()
    await request
    await page.getByRole('button', { name: 'Close Recalla' }).click()
    await expect(assistant(page)).toHaveCount(0)
    const finished = page.waitForResponse((item) => item.request().method() === 'POST' && messagePath.test(item.url()))
    release()
    expect((await finished).ok()).toBe(true)
  } finally { release() }
  await launcher(page).click()
  await expect(page.getByRole('article', { name: 'Conversation turn' })).toContainText('Keep this request in flight')
  await expect(page.getByText('Rule-based guidance', { exact: true }).first()).toBeVisible()

  await message(page).fill('Private unsent draft.')
  await page.getByLabel('Personal context').uncheck()
  await page.getByRole('link', { name: 'Analytics', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Analytics', exact: true })).toBeVisible()
  await expect(message(page)).toHaveValue('Private unsent draft.')
  await page.getByRole('button', { name: 'Expand to full-screen' }).click()
  await expect(page).toHaveURL(/\/recalla\/[0-9a-f-]+$/)
  const fullUrl = page.url()
  await expect(message(page)).toHaveValue('Private unsent draft.')
  await expect(page.getByLabel('Personal context')).not.toBeChecked()
  await expect(page.getByRole('article', { name: 'Conversation turn' })).toContainText('Keep this request in flight')
  await page.screenshot({ path: testInfo.outputPath('expanded-conversation.png'), animations: 'disabled' })
  await page.getByRole('button', { name: 'Minimize to floating assistant' }).click()
  await expect(page).toHaveURL(/\/analytics$/)
  await expect(assistant(page)).toBeVisible()
  await expect(message(page)).toHaveValue('Private unsent draft.')
  expect(creates).toBe(1)
  expect(sends).toBe(1)

  await signOut(page)
  await expect(launcher(page)).toHaveCount(0)
  await register(page, 'recalla661-other@example.invalid')
  await launcher(page).click()
  await expect(message(page)).toHaveValue('')
  await expect(page.getByLabel('Personal context')).toBeChecked()
  await expect(assistant(page)).not.toContainText('Keep this request in flight')
  await page.goto(fullUrl)
  await expect(page.getByRole('alert')).toContainText('not found')
})

test('hides Recalla in both tabs during standard and adaptive formal assessments', async ({ page, context }) => {
  test.setTimeout(75_000)
  await register(page, 'recalla661-assessment@example.invalid')
  await page.getByRole('link', { name: 'My Skills', exact: true }).click()
  await page.getByRole('button', { name: 'Add skill', exact: true }).click()
  const picker = page.getByRole('dialog', { name: 'Add skill' })
  await picker.getByLabel('Search catalogue').fill('Python')
  await picker.getByRole('radio', { name: /^Python/ }).check()
  await picker.getByRole('button', { name: 'Track skill' }).click()
  await page.getByRole('link', { name: 'Python', exact: true }).click()
  await page.getByRole('link', { name: 'Recall this skill' }).click()
  await expect(page.getByRole('combobox', { name: 'Skill' })).toHaveValue(/^\d+$/)
  await expect(page.getByRole('combobox', { name: 'Focus' })).toHaveValue('recall')
  await message(page).fill('Keep this draft during the assessment.')

  const exam = await context.newPage()
  await exam.goto('/assessments')
  await exam.getByRole('combobox', { name: 'Assessment skill' }).selectOption({ label: 'Python' })
  await exam.getByRole('combobox', { name: 'Assessment difficulty' }).selectOption('beginner')
  const card = exam.getByRole('article').filter({ has: exam.getByRole('heading', { name: 'Python data review', exact: true }) })
  await card.getByRole('link', { name: 'View assessment' }).click()
  await exam.getByRole('button', { name: 'Start assessment' }).click()
  await expect(exam.getByRole('heading', { name: 'Question 1 of 3' })).toBeVisible()
  await expect(launcher(exam)).toHaveCount(0)
  await expect(assistant(page)).toHaveCount(0)
  await expect(launcher(page)).toHaveCount(0)
  await exam.getByRole('radio', { name: '[4, 6]', exact: true }).check()
  await exam.getByRole('button', { name: 'Next question' }).click()
  await exam.getByLabel('Short answer').fill('None')
  await exam.getByRole('button', { name: 'Next question' }).click()
  await exam.getByRole('radio', { name: 'Use len(rows) for the count' }).check()
  await exam.getByRole('button', { name: 'Submit assessment', exact: true }).click()
  await exam.getByRole('button', { name: 'Confirm submission' }).click()
  await expect(exam.getByRole('heading', { name: 'Assessment results' })).toBeVisible()
  await expect(assistant(page)).toBeVisible()
  await expect(message(page)).toHaveValue('Keep this draft during the assessment.')
  await exam.getByRole('link', { name: 'Understand my results' }).click()
  await expect(exam.getByRole('combobox', { name: 'Focus' })).toHaveValue('assessment')
  await expect(exam).toHaveURL(/\/result\/?$/)
  await exam.getByRole('button', { name: 'Close Recalla' }).click()

  await exam.goto('/assessments?mode=adaptive')
  await exam.getByRole('button', { name: 'Start adaptive assessment' }).click()
  await expect(exam.getByRole('heading', { name: 'Question 1 of up to 12' })).toBeVisible()
  await expect(launcher(exam)).toHaveCount(0)
  await expect(assistant(page)).toHaveCount(0)
  await exam.getByRole('button', { name: 'End assessment early' }).click()
  await exam.getByRole('button', { name: 'End and view result' }).click()
  await expect(exam.getByText(/Incomplete · You ended the assessment early/)).toBeVisible()
  await expect(assistant(page)).toBeVisible()
  await expect(message(page)).toHaveValue('Keep this draft during the assessment.')
  await exam.close()
})
