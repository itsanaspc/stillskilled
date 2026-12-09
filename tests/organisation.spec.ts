import { expect, test, type Page } from '@playwright/test'
import { fillRegistration, signOut } from './helpers'

const switcher = (page: Page) => page.getByRole('combobox', { name: 'Switch workspace' })
const nav = (page: Page) => page.getByRole('navigation', { name: 'Organisation', exact: true })
const dialog = (page: Page, title: string) => page.getByRole('dialog', { name: title })

async function register(page: Page, email: string) {
  await page.goto('/register')
  await fillRegistration(page, email)
  await expect(page).toHaveURL(/\/dashboard$/)
}

async function create(page: Page, name: string, slug: string) {
  await switcher(page).selectOption('/organisation?create=1')
  const form = dialog(page, 'Create organisation')
  await form.getByLabel('Organisation name').fill(name)
  await form.getByLabel('Workspace slug').fill(slug)
  await form.getByRole('button', { name: 'Create workspace' }).click()
  await expect(page.getByRole('heading', { name, exact: true })).toBeVisible()
  return new URL(page.url()).pathname
}

async function team(page: Page, name: string) {
  await nav(page).getByRole('link', { name: 'Teams', exact: true }).click()
  await page.getByRole('button', { name: 'Create team' }).click()
  const form = dialog(page, 'Create team')
  await form.getByLabel('Name', { exact: true }).fill(name)
  await form.getByLabel('Department').fill('Engineering')
  await form.getByRole('button', { name: 'Create team' }).click()
  await expect(page.getByRole('button', { name, exact: true })).toBeVisible()
}

async function requirement(page: Page) {
  await nav(page).getByRole('link', { name: 'Competencies' }).click()
  await page.getByRole('button', { name: 'Define competency' }).click()
  const form = dialog(page, 'Define a competency')
  await form.getByLabel('Search skill catalogue').fill('Python')
  await form.getByLabel('Required skill').selectOption({ label: 'Python' })
  await form.getByRole('button', { name: 'Create requirement' }).click()
  await expect(page.getByText('Python', { exact: true })).toBeVisible()
}

async function theme(page: Page, value: 'light' | 'dark') {
  if (await page.locator('html').getAttribute('data-theme') !== value) {
    await page.getByRole('button', { name: 'Switch to ' + value + ' theme' }).click()
  }
  await expect(page.locator('html')).toHaveAttribute('data-theme', value)
}

test('switches tenant workspaces and renders a real team dashboard at desktop and mobile sizes', async ({ page }, testInfo) => {
  test.setTimeout(85_000)
  await page.setViewportSize({ width: 1440, height: 960 })
  await register(page, 'organisation-switcher@example.invalid')
  const harbour = await create(page, 'Harbour Engineering', 'harbour-engineering')
  await team(page, 'Platform Engineering')
  await requirement(page)
  await nav(page).getByRole('link', { name: 'Job roles' }).click()
  await page.getByRole('button', { name: 'Create job role' }).click()
  const role = dialog(page, 'Create job role')
  await role.getByLabel('Name', { exact: true }).fill('Software Engineer')
  await role.getByRole('button', { name: 'Create job role' }).click()
  await expect(page.getByRole('button', { name: 'Software Engineer' })).toBeVisible()
  await nav(page).getByRole('link', { name: 'Teams', exact: true }).click()
  await page.getByRole('button', { name: 'Platform Engineering', exact: true }).click()
  const teamDetail = dialog(page, 'Platform Engineering')
  await teamDetail.getByRole('button', { name: 'Assign member' }).click()
  const assignment = dialog(page, 'Add team member')
  await assignment.getByLabel('Active member').selectOption({ label: 'Sample Person · Owner' })
  await assignment.getByRole('button', { name: 'Assign member' }).click()
  await expect(teamDetail.getByText('Sample Person')).toBeVisible()
  await teamDetail.getByRole('button', { name: 'Close dialog' }).click()
  await nav(page).getByRole('link', { name: 'Overview' }).click()
  await expect(page.getByRole('heading', { name: 'Team competency coverage' })).toBeVisible()
  await expect(page.getByRole('progressbar', { name: 'Platform Engineering' })).toBeVisible()

  for (const [size, width, height] of [['desktop', 1440, 960], ['mobile', 390, 844]] as const) {
    await page.setViewportSize({ width, height })
    for (const mode of ['light', 'dark'] as const) {
      await theme(page, mode)
      await expect(page.getByRole('heading', { name: 'Harbour Engineering' })).toBeVisible()
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
      await page.screenshot({ path: testInfo.outputPath(size + '-' + mode + '.png'), animations: 'disabled' })
    }
  }
  await page.setViewportSize({ width: 1440, height: 960 })
  await page.getByRole('button', { name: 'Ask Recalla', exact: true }).click()
  const recalla = dialog(page, 'Recalla assistant')
  await expect(recalla).toBeVisible()
  await expect(recalla.getByRole('textbox', { name: 'Message' })).toHaveValue('')
  await page.keyboard.press('Escape')

  const studio = await create(page, 'Sequoia Training', 'sequoia-training')
  await expect(page.getByText('Platform Engineering', { exact: true })).toHaveCount(0)
  await expect(page.getByText('No teams in this view')).toBeVisible()
  await switcher(page).selectOption(harbour)
  await expect(page.getByRole('progressbar', { name: 'Platform Engineering' })).toBeVisible()
  await switcher(page).selectOption('/dashboard')
  await expect(page).toHaveURL(/\/dashboard$/)
  await switcher(page).selectOption(studio)
  await expect(page.getByRole('heading', { name: 'Sequoia Training' })).toBeVisible()
  await signOut(page)
  await expect(switcher(page)).toHaveCount(0)
})

test('claims a link, confirms identity, completes shared evidence and revokes tenant access', async ({ page, browser }) => {
  test.setTimeout(90_000)
  await register(page, 'organisation-owner@example.invalid')
  const root = await create(page, 'Bridge Analytics', 'bridge-analytics')
  await team(page, 'Analytics Delivery')
  await requirement(page)
  await nav(page).getByRole('link', { name: 'Members' }).click()
  await page.getByRole('button', { name: 'Invite member' }).click()
  const invite = dialog(page, 'Invite a member')
  await invite.getByLabel('Intended email').fill('organisation-member@example.invalid')
  await invite.getByRole('combobox', { name: 'Team', exact: true }).selectOption({ label: 'Analytics Delivery' })
  await invite.getByRole('button', { name: 'Create invitation link' }).click()
  const issued = dialog(page, 'Invitation link')
  const url = await issued.getByRole('textbox', { name: 'Invitation link' }).inputValue()
  expect(url).toMatch(/\/organisation\/join#[A-Za-z0-9_-]{43}$/)
  await issued.getByRole('button', { name: 'Close dialog' }).click()

  const context = await browser.newContext({ baseURL: new URL(page.url()).origin })
  try {
    const member = await context.newPage()
    await member.goto(url)
    await member.getByRole('main').getByRole('link', { name: 'Create account' }).click()
    await fillRegistration(member, 'organisation-member@example.invalid')
    await expect(member).toHaveURL(/\/organisation\/join#/)
    await member.getByRole('button', { name: 'Accept invitation' }).click()
    await expect(member.getByText('Awaiting administrator identity confirmation')).toBeVisible()
    expect((await member.request.get('/api/v1/organisations/' + root.split('/').at(-1) + '/')).status()).toBe(404)
    await page.reload()
    const memberRow = page.getByRole('listitem').filter({ hasText: 'organisation-member@example.invalid' }).filter({ has: page.getByRole('button', { name: 'Confirm identity' }) })
    await memberRow.getByRole('button', { name: 'Confirm identity' }).click()
    const confirmation = dialog(page, 'Confirm member identity')
    await confirmation.getByRole('checkbox').check()
    await confirmation.getByRole('button', { name: 'Activate membership' }).click()

    await member.reload()
    await member.getByRole('link', { name: 'Open workspace' }).click()
    await expect(member.getByRole('heading', { name: 'My overview' })).toBeVisible()
    await expect(nav(member).getByRole('link', { name: 'Members' })).toHaveCount(0)
    await nav(member).getByRole('link', { name: 'Competencies' }).click()
    await member.getByRole('button', { name: 'Track personally' }).click()
    await expect(member.getByText('Python was added to your personal skills.')).toBeVisible()
    await nav(page).getByRole('link', { name: 'Assignments' }).click()
    await page.getByRole('button', { name: 'Assign learning' }).click()
    const assign = dialog(page, 'Assign learning')
    await assign.getByLabel('Assigned member').selectOption({ label: 'Sample Person · organisation-member@example.invalid' })
    await assign.getByLabel('Requirement').selectOption({ label: 'Python · Entire organisation' })
    await assign.getByLabel('Activity type').selectOption('assessment')
    await assign.getByLabel('Catalogue item').selectOption({ label: 'Python data review' })
    await assign.getByRole('button', { name: 'Create assignment' }).click()
    await expect(page.getByText('Python data review', { exact: true })).toBeVisible()

    await nav(member).getByRole('link', { name: 'Assignments' }).click()
    await member.getByRole('link', { name: 'Open activity' }).click()
    await member.getByRole('button', { name: 'Start assessment' }).click()
    await member.getByRole('radio', { name: '[4, 6]', exact: true }).check()
    await member.getByRole('button', { name: 'Next question' }).click()
    await member.getByLabel('Short answer').fill('None')
    await member.getByRole('button', { name: 'Next question' }).click()
    await member.getByRole('radio', { name: 'Use len(rows) for the count' }).check()
    await member.getByRole('button', { name: 'Submit assessment', exact: true }).click()
    await member.getByRole('button', { name: 'Confirm submission' }).click()
    await expect(member.getByRole('heading', { name: 'Assessment results' })).toBeVisible()

    await switcher(member).selectOption(root)
    await nav(member).getByRole('link', { name: 'My evidence' }).click()
    await member.getByRole('button', { name: 'Share observation' }).click()
    await dialog(member, 'Share this assessment observation?').getByRole('button', { name: 'Share with organisation' }).click()
    await expect(member.getByRole('button', { name: 'Withdraw sharing' })).toBeVisible()
    await nav(page).getByRole('link', { name: 'Reports' }).click()
    await expect(page.getByText('Requirement met', { exact: true })).toBeVisible()
    const download = page.waitForEvent('download')
    await page.getByRole('button', { name: 'Export CSV' }).click()
    expect((await download).suggestedFilename()).toBe('stillskilled-competency.csv')

    await member.getByRole('button', { name: 'Withdraw sharing' }).click()
    await dialog(member, 'Withdraw evidence sharing?').getByRole('button', { name: 'Withdraw sharing' }).click()
    await expect(member.getByRole('button', { name: 'Share observation' })).toBeVisible()
    await page.reload()
    await expect(page.getByText('Requirement met', { exact: true })).toHaveCount(0)
    await nav(page).getByRole('link', { name: 'Members' }).click()
    await page.getByRole('listitem').filter({ hasText: 'organisation-member@example.invalid' }).getByRole('button', { name: 'Remove', exact: true }).click()
    await dialog(page, 'Remove member?').getByRole('button', { name: 'Remove membership' }).click()
    await expect(page.getByText('removed', { exact: true })).toBeVisible()
    await member.reload()
    await expect(member.getByRole('link', { name: 'Return to your workspaces' })).toBeVisible()
    await switcher(member).selectOption('/dashboard')
    await expect(member).toHaveURL(/\/dashboard$/)
  } finally {
    await context.close()
  }
})

