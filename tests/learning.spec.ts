import { spawnSync } from 'node:child_process'
import { mkdir } from 'node:fs/promises'
import { basename, dirname, resolve } from 'node:path'
import { expect, test, type Page } from '@playwright/test'
import { fillRegistration, login, password, signOut } from './helpers'

async function register(page: Page, email: string) {
  await page.goto('/register')
  await fillRegistration(page, email)
  await expect(page.getByRole('heading', { name: 'Personal overview' })).toBeVisible()
}

async function signInLearningFixture(page: Page, email: string) {
  const database = resolve(process.env.SKILLEXPIRY_TEST_DB ?? '')
  expect(dirname(dirname(database))).toBe(resolve('.qa'))
  expect(basename(dirname(database))).toMatch(/^browser-/)
  expect(basename(database)).toBe('accounts.sqlite3')
  const create = spawnSync(process.env.SKILLEXPIRY_TEST_PYTHON || 'python', [
    'manage.py', 'shell', '--settings=config.settings.test', '-c', [
      'import os',
      'from django.contrib.auth import get_user_model',
      'get_user_model().objects.create_user(email=os.environ["STILLSKILLED_TEST_LEARNING_EMAIL"], password=os.environ["STILLSKILLED_TEST_LEARNING_PASSWORD"])',
    ].join('\n'),
  ], {
    cwd: resolve('backend'), encoding: 'utf8', env: {
      ...process.env, SKILLEXPIRY_TEST_DB: database,
      STILLSKILLED_TEST_LEARNING_EMAIL: email, STILLSKILLED_TEST_LEARNING_PASSWORD: password,
    },
  })
  expect(create.status, create.stderr || create.error?.message).toBe(0)
  await page.goto('/login')
  await login(page, email)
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

async function theme(page: Page, desired: 'light' | 'dark') {
  const root = page.locator('html')
  if (await root.getAttribute('data-theme') !== desired) await page.getByRole('button', { name: 'Switch to ' + desired + ' theme' }).click()
  await expect(root).toHaveAttribute('data-theme', desired)
}

async function capture(page: Page, filename: string, fullPage = true) {
  const path = process.env.STILLSKILLED_LEARNING_SCREENSHOTS
  if (!path) return
  await mkdir(path, { recursive: true })
  await page.evaluate(() => window.scrollTo(0, 0))
  await page.screenshot({ path: path + '/' + filename + '.png', fullPage, animations: 'disabled' })
}

async function captureToday(page: Page) {
  if (!process.env.STILLSKILLED_LEARNING_SCREENSHOTS) return
  const initial = page.viewportSize()!
  for (const [label, width, height] of [['desktop', 1440, 1024], ['mobile', 390, 844]] as const) {
    await page.setViewportSize({ width, height })
    for (const mode of ['light', 'dark'] as const) {
      await theme(page, mode)
      await expect(page.getByRole('article', { name: 'Next planned activity' })).toBeVisible()
      await capture(page, 'today-' + label + '-' + mode)
    }
  }
  await page.setViewportSize(initial)
  await theme(page, 'light')
}

async function learningSetup(page: Page, minutes: number, activities: number) {
  const { csrf_token } = await (await page.request.get('/api/v1/auth/csrf/')).json()
  const response = await page.request.patch('/api/v1/me/learning/preferences/', {
    headers: { 'X-CSRFToken': csrf_token },
    data: { daily_minutes: minutes, max_activities: activities, days: [0, 1, 2, 3, 4, 5, 6] },
  })
  expect(response.ok()).toBeTruthy()
}

test('plans daily and weekly learning, records feedback and isolates saved work', async ({ page }) => {
  test.slow()
  await register(page, 'learning-owner@example.com')
  await trackPython(page)
  await page.getByRole('link', { name: 'Learning Plan', exact: true }).click()
  await expect(page.getByRole('tab', { name: 'Today', exact: true })).toHaveAttribute('aria-selected', 'true')
  await page.getByRole('button', { name: 'Preferences', exact: true }).click()
  const preferences = page.getByRole('dialog', { name: 'Learning preferences' })
  await expect(preferences.getByRole('heading', { name: 'Learning schedule' })).toBeVisible()
  await capture(page, 'preferences-desktop-light', false)
  await preferences.getByRole('button', { name: '15 min', exact: true }).click()
  await preferences.getByLabel('Maximum activities per day').fill('1')
  await preferences.getByLabel('Saturday').check()
  await preferences.getByLabel('Sunday').check()
  await preferences.getByLabel('Reading', { exact: true }).check()
  await preferences.getByLabel('Target skill').selectOption({ label: 'Python' })
  await preferences.getByRole('button', { name: 'Add goal' }).click()
  await preferences.getByLabel('Learning objective').fill('Review Python control flow')
  await preferences.getByRole('button', { name: 'Save preferences' }).click()
  await expect(page.getByText('Learning preferences saved.')).toBeVisible()
  await page.getByRole('button', { name: 'Generate daily plan' }).click()
  await expect(page.getByText('Daily plan generated.')).toBeVisible()
  const featured = page.getByRole('article', { name: 'Next planned activity' })
  await expect(featured.getByRole('button', { name: 'Start learning', exact: true })).toHaveCount(1)
  const featuredTitle = await featured.getByRole('heading').innerText()
  const suggestions = page.getByRole('complementary').filter({ has: page.getByRole('heading', { name: 'Recommended next steps' }) })
  await expect(suggestions.getByRole('button', { name: featuredTitle, exact: true })).toHaveCount(0)
  await captureToday(page)

  await featured.getByRole('button', { name: 'Start learning', exact: true }).click()
  const detail = page.getByRole('dialog')
  await expect(detail.getByText('In progress', { exact: true })).toBeVisible()
  await detail.getByText('Why this was recommended').click()
  await expect(detail.getByText(/Ranking priority \d+\/100/)).toBeVisible()
  await expect(detail.getByRole('heading', { name: 'Learning objective' })).toBeVisible()
  const external = detail.getByRole('link', { name: /Open resource at/ })
  if (await external.count()) await expect(external).toHaveAttribute('rel', 'noreferrer noopener')
  await detail.getByRole('button', { name: 'Complete activity', exact: true }).click()
  const completion = page.getByRole('dialog', { name: 'Complete activity' })
  await completion.getByLabel('Actual minutes (optional)').fill('11')
  await completion.getByRole('button', { name: 'Complete activity', exact: true }).click()
  await expect(page.getByRole('list', { name: 'Scheduled activities' }).getByText('Completed', { exact: true })).toBeVisible()
  await expect(page.getByRole('tabpanel', { name: 'Today' }).getByText('You’ve finished the remaining activities for this day.')).toBeVisible()
  await page.getByRole('button', { name: /More actions for/ }).click()
  await page.getByRole('button', { name: 'Give feedback' }).click()
  await page.getByRole('dialog', { name: 'Give feedback' }).getByLabel('Feedback').selectOption('helpful')
  await page.getByRole('button', { name: 'Save feedback' }).click()
  await expect(page.getByText('Feedback saved.')).toBeVisible()

  await page.getByRole('tab', { name: 'Weekly Plan' }).click()
  await page.getByRole('button', { name: 'Generate weekly plan' }).click()
  await expect(page.getByText('Weekly plan generated.')).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Weekly planner' })).toBeVisible()
  await expect(page.getByRole('group', { name: 'Days in selected week' }).getByRole('button')).toHaveCount(7)
  await capture(page, 'week-desktop-light')
  await page.reload()
  await expect(page.getByRole('list', { name: 'Scheduled activities' }).getByText('Completed', { exact: true })).toBeVisible()
  await page.getByRole('link', { name: 'Assessments', exact: true }).click()
  await page.getByRole('combobox', { name: 'Assessment skill' }).selectOption({ label: 'Python' })
  await page.getByRole('combobox', { name: 'Assessment difficulty' }).selectOption('beginner')
  await page.getByRole('article').filter({ has: page.getByRole('heading', { name: 'Python data review', exact: true }) })
    .getByRole('link', { name: 'View assessment' }).click()
  await page.getByRole('button', { name: 'Start assessment' }).click()
  await page.getByRole('radio', { name: '[4, 6]', exact: true }).check()
  await page.getByRole('button', { name: 'Next question' }).click()
  await page.getByLabel('Short answer').fill('Incorrect')
  await page.getByRole('button', { name: 'Next question' }).click()
  await page.getByRole('radio', { name: 'Use len(rows) for the count' }).check()
  await page.getByRole('button', { name: 'Submit assessment', exact: true }).click()
  await page.getByRole('button', { name: 'Confirm submission' }).click()
  await expect(page.getByRole('heading', { name: 'Assessment results' })).toBeVisible()
  await page.goto('/learning?view=insights')
  const panel = page.getByRole('tabpanel', { name: 'Insights' })
  await expect(panel.getByRole('heading', { name: 'Weekly learning progress' })).toBeVisible()
  await expect(panel.getByText('11 min', { exact: true })).toBeVisible()
  await expect(panel.getByText('Review suggested', { exact: true })).toBeVisible()
  await expect(panel.getByText('Demonstrated answer', { exact: true }).first()).toBeVisible()
  await panel.getByText('Evidence details', { exact: true }).first().click()
  await expect(panel.getByText(/Limited assessment evidence from one question/).first()).toBeVisible()
  await capture(page, 'insights-desktop-light')
  const weekly = await (await page.request.get('/api/v1/me/learning/plans/')).json()
  const saved = weekly.results.find((plan: { items: unknown[] }) => plan.items.length)
  await signOut(page)
  await register(page, 'learning-isolated@example.com')
  await page.goto('/learning')
  await expect(page.getByText('No recommendations yet')).toBeVisible()
  expect((await page.request.get('/api/v1/me/learning/plans/' + saved.id + '/')).status()).toBe(404)
})

test('fits all planner views and preferences at six widths in light and dark themes', async ({ page }) => {
  test.slow()
  await register(page, 'learning-mobile@example.com')
  await page.goto('/learning')
  await expect(page.getByRole('heading', { name: 'Learning Plan', exact: true })).toBeVisible()
  await expect(page.getByText('No recommendations yet')).toBeVisible()
  await trackPython(page)
  await learningSetup(page, 30, 2)
  await page.goto('/learning')
  await page.getByRole('button', { name: 'Generate daily plan' }).click()
  await expect(page.getByText('Daily plan generated.')).toBeVisible()
  for (const width of [360, 390, 768, 1024, 1440, 1920]) {
    await page.setViewportSize({ width, height: 880 })
    for (const mode of ['light', 'dark'] as const) {
      await theme(page, mode)
      for (const view of ['Today', 'Weekly Plan', 'Insights']) {
        await page.getByRole('tab', { name: view, exact: true }).click()
        await expect(page.getByRole('tabpanel', { name: view, exact: true })).toBeVisible()
        if (view === 'Today') {
          const button = page.getByRole('article', { name: 'Next planned activity' }).getByRole('button', { name: 'Start learning' })
          await button.evaluate((control) => control.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'instant' }))
          await expect(button).toBeInViewport({ ratio: .98 })
          const bounds = await button.boundingBox()
          expect(bounds?.x).toBeGreaterThanOrEqual(0)
          expect(bounds!.x + bounds!.width).toBeLessThanOrEqual(width)
        }
        if (view === 'Weekly Plan') await expect(page.getByRole('heading', { name: 'Weekly planner' })).toBeVisible()
        expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
      }
      await expect(page.getByText('No graded topic evidence yet')).toBeVisible()
      await page.getByRole('button', { name: 'Preferences', exact: true }).click()
      const drawer = page.getByRole('dialog', { name: 'Learning preferences' })
      await expect(drawer.getByRole('button', { name: 'Save preferences' })).toBeInViewport()
      const bounds = await drawer.boundingBox()
      expect(bounds?.x).toBeGreaterThanOrEqual(0)
      expect(bounds!.x + bounds!.width).toBeLessThanOrEqual(width)
      await page.keyboard.press('Escape')
      await expect(drawer).toHaveCount(0)
    }
  }
})

test('supports keyboard navigation, preference cancellation, overflow actions and plan refresh', async ({ page }) => {
  test.slow()
  await signInLearningFixture(page, 'learning-keyboard@example.com')
  await trackPython(page)
  await learningSetup(page, 30, 2)
  await page.goto('/learning')
  const tab = page.getByRole('tab', { name: 'Today', exact: true })
  await tab.focus()
  await page.keyboard.press('ArrowRight')
  await expect(page.getByRole('tab', { name: 'Weekly Plan' })).toBeFocused()
  await page.keyboard.press('End')
  await expect(page.getByRole('tab', { name: 'Insights' })).toBeFocused()
  await page.keyboard.press('Home')
  await expect(tab).toBeFocused()

  const opener = page.getByRole('button', { name: 'Preferences', exact: true })
  await opener.focus()
  await page.keyboard.press('Enter')
  const drawer = page.getByRole('dialog', { name: 'Learning preferences' })
  await page.keyboard.press('Tab')
  await expect(drawer.locator(':focus')).toBeVisible()
  await drawer.getByRole('button', { name: 'Custom', exact: true }).click()
  await expect(drawer.getByLabel('Daily minutes', { exact: true })).toBeFocused()
  await drawer.getByLabel('Daily minutes', { exact: true }).fill('25')
  await page.keyboard.press('Escape')
  await expect(drawer.getByRole('alert')).toContainText('Discard your unsaved preferences?')
  await expect(drawer.getByRole('button', { name: 'Keep editing' })).toBeFocused()
  await drawer.getByRole('button', { name: 'Discard changes' }).click()
  await expect(opener).toBeFocused()
  await expect(page.getByLabel('Selected day summary')).toContainText('30 min')

  await page.getByRole('button', { name: 'Generate daily plan' }).click()
  await expect(page.getByText('Daily plan generated.')).toBeVisible()
  await expect(page.getByText(/In your plan ·/).first()).toBeVisible()
  const featured = page.getByRole('article', { name: 'Next planned activity' })
  const overflow = featured.getByRole('button', { name: /More actions for/ })
  await overflow.focus()
  await page.keyboard.press('Enter')
  await expect(featured.getByRole('button', { name: 'Reschedule', exact: true })).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(featured.getByRole('button', { name: 'Reschedule', exact: true })).toBeHidden()
  await expect(overflow).toBeFocused()
  await overflow.click()
  await featured.getByRole('button', { name: 'Reschedule', exact: true }).click()
  const reschedule = page.getByRole('dialog', { name: 'Reschedule' })
  const { today } = await (await page.request.get('/api/v1/me/learning/preferences/')).json()
  const tomorrow = new Date(Date.parse(today + 'T00:00:00Z') + 86_400_000).toISOString().slice(0, 10)
  await reschedule.getByLabel('New learning date').fill(tomorrow)
  await reschedule.getByRole('button', { name: 'Reschedule', exact: true }).click()
  await expect(page.getByText('Rescheduled', { exact: true })).toBeVisible()
  await featured.getByRole('button', { name: /More actions for/ }).click()
  await featured.getByRole('button', { name: 'Replace', exact: true }).click()
  await page.getByRole('dialog', { name: 'Replace' }).getByRole('button', { name: 'Replace', exact: true }).click()
  await expect(page.getByRole('dialog')).toHaveCount(0)
  await featured.getByRole('button', { name: /More actions for/ }).click()
  await featured.getByRole('button', { name: 'Skip', exact: true }).click()
  await page.getByRole('dialog', { name: 'Skip' }).getByRole('button', { name: 'Skip', exact: true }).click()
  await expect(page.getByText('Skipped', { exact: true })).toBeVisible()
  await page.getByRole('tab', { name: 'Weekly Plan' }).click()
  const weekly = page.getByRole('tabpanel', { name: 'Weekly Plan' })
  const days = weekly.getByRole('group', { name: 'Days in selected week' })
  const currentDay = days.locator('[aria-current="date"]')
  await weekly.getByRole('button', { name: 'Next week' }).click()
  await expect(days.getByRole('button', { pressed: true })).toBeVisible()
  await expect(currentDay).toHaveCount(0)
  await weekly.getByRole('button', { name: 'Today', exact: true }).click()
  await expect(currentDay).toHaveAttribute('aria-pressed', 'true')
  await weekly.getByRole('button', { name: 'Refresh upcoming activities' }).click()
  await expect(page.getByText('Planned activities refreshed.')).toBeVisible()

  await opener.click()
  await drawer.getByRole('button', { name: 'Reset feedback influence' }).click()
  await drawer.getByRole('button', { name: 'Confirm reset' }).click()
  await expect(drawer.getByText('Feedback influence reset.')).toBeVisible()
})

test('recovers from a recommendation API failure and handles disabled planning', async ({ page }) => {
  await signInLearningFixture(page, 'learning-error@example.com')
  let fail: () => void = () => undefined
  const gate = new Promise<void>((resolve) => { fail = resolve })
  await page.route('**/api/v1/me/learning/recommendations/**', async (route) => {
    await gate
    await route.fulfill({ status: 503, json: { detail: 'Recommendations temporarily unavailable.' } })
  })
  await page.goto('/learning')
  try {
    await expect(page.getByText('Loading recommendations…')).toBeVisible()
  } finally {
    fail()
  }
  await expect(page.getByRole('alert')).toContainText('Recommendations temporarily unavailable.')
  await page.unroute('**/api/v1/me/learning/recommendations/**')
  await page.getByRole('button', { name: 'Retry', exact: true }).click()
  await expect(page.getByText('No recommendations yet')).toBeVisible()
  await page.getByRole('button', { name: 'Preferences', exact: true }).click()
  const drawer = page.getByRole('dialog', { name: 'Learning preferences' })
  await drawer.getByRole('checkbox', { name: 'Enable personalized planning' }).uncheck()
  await drawer.getByRole('button', { name: 'Save preferences' }).click()
  await expect(page.getByText('Recommendations are paused')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Generate daily plan' })).toBeDisabled()
})
