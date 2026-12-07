import { expect, test, type Page } from '@playwright/test'

const password = 'Cloudy!Marigold!Poetry55'

async function fillRegistration(page: Page, email: string, secret = password) {
  await page.getByLabel('First name').fill('Sample')
  await page.getByLabel('Last name').fill('Person')
  await page.getByLabel('Email address').fill(email)
  await page.getByLabel('Password', { exact: true }).fill(secret)
  await page.getByLabel('Confirm password').fill(secret)
  await page.getByRole('button', { name: 'Create account', exact: true }).click()
}

async function login(page: Page, email: string, secret = password) {
  await page.getByLabel('Email address').fill(email)
  await page.getByLabel('Password', { exact: true }).fill(secret)
  await page.getByRole('button', { name: 'Log in', exact: true }).click()
}

async function signOut(page: Page) {
  await page.getByRole('button', { name: 'Sign out', exact: true }).click()
  await expect(page).toHaveURL(/\/login$/)
}

test('protects workspace routes and explains recovery availability', async ({ page }) => {
  await page.goto('/settings?view=account')
  await expect(page).toHaveURL(/\/login$/)
  await expect(page.getByRole('heading', { name: 'Log in to SkillExpiry' })).toBeVisible()
  expect((await page.request.get('/api/v1/me/')).status()).toBe(403)
  await page.getByRole('link', { name: 'Forgot password?' }).click()
  await expect(page.getByText(/recovery and email verification are unavailable/)).toBeVisible()
  await expect(page.getByRole('textbox')).toHaveCount(0)
  await page.getByRole('link', { name: 'Return to login' }).click()
  await expect(page.getByRole('heading', { name: 'Log in to SkillExpiry' })).toBeVisible()
})

test('validates passwords and handles successful and duplicate registrations', async ({ page }) => {
  await page.goto('/register')
  await fillRegistration(page, 'Validation@EXAMPLE.COM', '123456789012')
  await expect(page.getByRole('alert')).toContainText('Password')
  await fillRegistration(page, 'Validation@EXAMPLE.COM')
  await expect(page.getByRole('heading', { name: 'Personal overview' })).toBeVisible()
  const me = await (await page.request.get('/api/v1/me/')).json()
  expect(me.email).toBe('validation@example.com')
  expect(me.access_category).toBe('individual')
  await signOut(page)
  await page.goto('/register')
  await fillRegistration(page, 'VALIDATION@example.com')
  await expect(page.getByRole('alert')).toContainText('An account could not be created with this email.')
})

test('restores sessions, saves profiles, preserves the demo, and isolates it by account', async ({ page }) => {
  await page.goto('/settings')
  await page.locator('.auth-card').getByRole('link', { name: 'Create account' }).click()
  await fillRegistration(page, 'workspace.a@example.com')
  await expect(page).toHaveURL(/\/settings$/)
  await page.getByLabel('Job title').fill('Sample engineer')
  await page.getByRole('button', { name: 'Save account profile' }).click()
  await expect(page.getByRole('status').filter({ hasText: 'Account profile saved.' })).toBeVisible()
  await page.getByLabel('Theme', { exact: true }).selectOption('dark')
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
  await page.reload()
  await expect(page.getByLabel('Job title')).toHaveValue('Sample engineer')
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')

  const csrf = await (await page.request.get('/api/v1/auth/csrf/')).json()
  const escalation = await page.request.patch('/api/v1/me/', {
    data: { is_superuser: true, job_title: 'Do not save' },
    headers: { 'X-CSRFToken': csrf.csrf_token },
  })
  expect(escalation.status()).toBe(400)
  expect((await (await page.request.get('/api/v1/me/')).json()).job_title).toBe('Sample engineer')

  await page.goto('/skills')
  await page.getByRole('button', { name: 'Add skill' }).click()
  await page.getByLabel('Skill name').fill('Account A sample skill')
  await page.getByRole('button', { name: 'Save skill' }).click()
  await expect(page.getByRole('link', { name: 'Account A sample skill' })).toBeVisible()

  await signOut(page)
  expect((await page.request.get('/api/v1/me/')).status()).toBe(403)
  await page.locator('.auth-card').getByRole('link', { name: 'Create account' }).click()
  await fillRegistration(page, 'workspace.b@example.com')
  await expect(page.getByRole('heading', { name: 'My Skills' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Account A sample skill' })).toHaveCount(0)
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light')
  await signOut(page)
  await login(page, 'workspace.a@example.com', 'Incorrect example password')
  await expect(page.getByRole('alert')).toContainText('The email or password is incorrect.')
  await login(page, 'workspace.a@example.com')
  await expect(page.getByRole('link', { name: 'Account A sample skill' })).toBeVisible()
  const localData = await page.evaluate(() => Object.values(localStorage).join(' '))
  expect(localData).not.toContain('workspace.a@example.com')
  expect(localData).not.toContain(password)

  await page.setViewportSize({ width: 390, height: 830 })
  await page.getByRole('button', { name: 'Open navigation' }).click()
  await expect(page.getByRole('button', { name: 'Close navigation' })).toBeFocused()
  await page.getByRole('navigation', { name: 'Workspace' }).getByRole('link', { name: 'Practice Centre' }).click()
  await expect(page.getByRole('heading', { name: 'Practice Centre' })).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
})

test('rejects missing CSRF tokens and surfaces login rate limits', async ({ page }) => {
  await page.goto('/login')
  const api = page.request
  const endpoint = '/api/v1/auth/login/'
  const email = 'rate-limit@example.com'
  const noToken = await api.post(endpoint, { data: { email, password } })
  expect(noToken.status()).toBe(403)
  expect((await noToken.json()).code).toBe('csrf_failed')
  for (let attempt = 0; attempt < 8; attempt += 1) {
    const { csrf_token } = await (await api.get('/api/v1/auth/csrf/')).json()
    const response = await api.post(endpoint, { data: { email, password }, headers: { 'X-CSRFToken': csrf_token } })
    expect(response.status()).toBe(401)
  }
  await login(page, email)
  await expect(page.getByRole('alert')).toContainText('Too many attempts. Try again later.')
})
