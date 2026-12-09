import { expect, test } from '@playwright/test'

test('frontends deny access to private development artifact paths', async ({ request }) => {
  for (const path of ['/.qa/security-fixture.json', '/.research-exports/security-fixture.json', '/test-results/security-fixture.json']) {
    const response = await request.get(path)
    expect(response.status()).toBe(403)
    expect(response.headers()['cache-control']).toContain('no-store')
  }
})

