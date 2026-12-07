import { expect, type Page } from '@playwright/test'

export const password = 'Cloudy!Marigold!Poetry55'

export async function fillRegistration(page: Page, email: string, secret = password) {
  await page.getByLabel('First name').fill('Sample')
  await page.getByLabel('Last name').fill('Person')
  await page.getByLabel('Email address').fill(email)
  await page.getByLabel('Password', { exact: true }).fill(secret)
  await page.getByLabel('Confirm password').fill(secret)
  await page.getByRole('button', { name: 'Create account', exact: true }).click()
}

export async function login(page: Page, email: string, secret = password) {
  await page.getByLabel('Email address').fill(email)
  await page.getByLabel('Password', { exact: true }).fill(secret)
  await page.getByRole('button', { name: 'Log in', exact: true }).click()
}

export async function signOut(page: Page) {
  await page.getByRole('button', { name: 'Sign out', exact: true }).click()
  await expect(page).toHaveURL(/\/login$/)
}

export async function createCustomSkill(page: Page, name: string) {
  await page.getByRole('button', { name: 'Add skill', exact: true }).click()
  const dialog = page.getByRole('dialog', { name: 'Add skill' })
  await dialog.getByRole('button', { name: 'Create custom skill', exact: true }).click()
  await dialog.getByLabel('Skill name').fill(name)
  await dialog.getByRole('combobox', { name: 'Category', exact: true }).selectOption({ label: 'Programming' })
  await dialog.getByRole('button', { name: 'Save skill', exact: true }).click()
}
