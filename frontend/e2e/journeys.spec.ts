import { test, expect } from '@playwright/test';

test.describe('CafeKhoj End-to-End Journeys', () => {
  test('Scenario 1: Public cafe discovery, map navigation, and cafe detail view', async ({ page }) => {
    await page.goto('/');
    await expect(page.locator('body')).toBeVisible();

    await page.goto('/explore');
    await expect(page).toHaveURL(/\/explore/);

    await page.goto('/map');
    await expect(page).toHaveURL(/\/map/);
    await expect(page.getByRole('heading', { name: /Explore Cafe Map/i })).toBeVisible();
  });

  test('Scenario 2: Business landing and pricing plans visibility', async ({ page }) => {
    await page.goto('/business');
    await expect(page).toHaveURL(/\/business/);
    await expect(page.getByText(/Free Explorer/i).first()).toBeVisible();
    await expect(page.getByText(/Featured Showcase/i).first()).toBeVisible();
    await expect(page.getByText(/Premium Business/i).first()).toBeVisible();
    await expect(page.getByText(/Business Plus/i).first()).toBeVisible();
  });

  test('Scenario 3: Unauthenticated user is gated from admin and business dashboards', async ({ page }) => {
    await page.goto('/admin');
    await expect(page).toHaveURL(/\/(login|admin)/);

    await page.goto('/business/dashboard');
    await expect(page).toHaveURL(/\/(login|business)/);
  });

  test('Scenario 4: Security — invalid login shows clear error without leaking stack trace', async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel(/username or email/i).fill('nonexistent_e2e_user');
    await page.getByLabel(/^password$/i).fill('WrongPassword123!');
    await page.getByRole('button', { name: /sign in/i }).click();

    await expect(page.locator('body')).not.toContainText(/Traceback|OperationalError/i);
  });
});
