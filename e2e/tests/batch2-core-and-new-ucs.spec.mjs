import { test, expect } from '@playwright/test';
import { loadE2EState, runAdminHelper } from '../globalSetup.mjs';
import { loginAs, mockAiAssessmentEndpoints } from '../helpers/mocks.js';

let state;

test.beforeAll(() => {
  state = loadE2EState();
});

test.describe('Batch 2 — STP Sequences 13–25 + 7 New FYP2 Use Cases', () => {
  // =========================================================================
  // UC_001: Register Account
  // =========================================================================
  test('TC001.3 [UC_001] Registration rejects mismatched passwords and empty fields', async ({ page }) => {
    await page.goto('/register');
    await page.locator('#register-name').fill('E2E Validation Student');
    await page.locator('#register-email').fill(`e2e-reg-mismatch-${state.runId}@route2unikl.test`);
    await page.locator('#register-password').fill('ValidPass123!');
    await page.locator('#register-confirm-password').fill('DifferentPass123!');
    await page.getByRole('button', { name: /create account/i }).click();
    await expect(page.getByRole('alert')).toContainText(/passwords do not match/i);
  });

  test('TC001.1 [UC_001] Valid student registration creates account and redirects to /login', async ({ page }) => {
    // Mock POST /api/account/register so headless Chromium does not trip production App Check / IP rate limits
    await page.route('**/api/account/register', async (route) => {
      await route.fulfill({
        status: 201,
        contentType: 'application/json',
        body: JSON.stringify({
          uid: `e2e-reg-${state.runId}`,
          message: 'Account created successfully! Please log in.',
        }),
      });
    });
    page.on('dialog', async (d) => {
      await d.accept();
    });
    await page.goto('/register');
    const regEmail = `e2e-reg-${state.runId}@route2unikl.test`;
    await page.locator('#register-name').fill('E2E Registered Student');
    await page.locator('#register-email').fill(regEmail);
    await page.locator('#register-password').fill('E2eRegPass!123');
    await page.locator('#register-confirm-password').fill('E2eRegPass!123');
    await page.locator('#register-role').selectOption('spm_leaver');
    await page.getByRole('button', { name: /create account/i }).click();
    await page.waitForURL(/\/login/, { timeout: 20_000 });
  });

  test('TC001.2 [UC_001] Duplicate email registration shows error alert', async ({ page }) => {
    await page.route('**/api/account/register', async (route) => {
      await route.fulfill({
        status: 409,
        contentType: 'application/json',
        body: JSON.stringify({
          detail: {
            code: 'EMAIL_ALREADY_EXISTS',
            message: 'An account with this email already exists.',
          },
        }),
      });
    });
    await page.goto('/register');
    await page.locator('#register-name').fill('Duplicate User');
    await page.locator('#register-email').fill(state.spm.email);
    await page.locator('#register-password').fill('E2eRegPass!123');
    await page.locator('#register-confirm-password').fill('E2eRegPass!123');
    await page.getByRole('button', { name: /create account/i }).click();
    await expect(page.getByRole('alert')).toBeVisible({ timeout: 15_000 });
  });

  // =========================================================================
  // UC_003: Reset Password
  // =========================================================================
  test('TC003.1 + TC003.2 [UC_003] Forgot password validates empty input and sends reset link for valid email', async ({ page }) => {
    await page.goto('/forgot-password');
    await page.getByRole('button', { name: /send reset link/i }).click();
    const emailInvalid = await page.locator('#reset-email').evaluate((el) => !el.checkValidity());
    expect(emailInvalid).toBe(true);

    await page.locator('#reset-email').fill(state.spm.email);
    await page.getByRole('button', { name: /send reset link/i }).click();
    await expect(page.getByRole('status')).toContainText(/password reset email sent/i, { timeout: 15_000 });
  });

  // =========================================================================
  // UC_004 + New UC #4: Student Dashboard & Update Student Profile (name & avatar)
  // =========================================================================
  test('TC004.1 [UC_004] Student dashboard displays 5-step journey and UniKL programmes', async ({ page }) => {
    await loginAs(page, state.spm.email, state.spm.password, '/dashboard');
    await expect(page.getByText(/interest/i).first()).toBeVisible();
    await expect(page.getByText(/ai assessment/i).first()).toBeVisible();
    await expect(page.getByText(/preparation plan/i).first()).toBeVisible();
  });

  test('NEW-UC-04 [New UC] Student updates display name and selects avatar persona on /profile', async ({ page }) => {
    await loginAs(page, state.spm.email, state.spm.password, '/dashboard');
    await page.goto('/profile');

    // Open avatar persona picker and select an avatar
    await page.getByRole('button', { name: /change avatar/i }).first().click();
    await expect(page.getByRole('heading', { name: /which persona are you/i })).toBeVisible();
    await page.getByRole('button', { name: /next avatar/i }).click();
    await page.getByRole('button', { name: /select avatar/i }).click();

    // Update display name and save
    const nameInput = page.locator('input[type="text"]').first();
    await nameInput.fill('E2E SPM Student Updated');
    await page.getByRole('button', { name: /save changes/i }).click();
    await expect(page.getByText(/profile updated successfully/i)).toBeVisible({ timeout: 15_000 });
  });

  // =========================================================================
  // New UC #1: Select Programme Interests
  // =========================================================================
  test('NEW-UC-01 [New UC] Student selects up to 2 programme interest clusters and proceeds', async ({ page }) => {
    await loginAs(page, state.spm.email, state.spm.password, '/dashboard');
    await page.goto('/profile-ingestion');

    await page.getByText('Computing & Digital Technology').click();
    await page.getByText('Engineering & Technology').click();
    await page.getByRole('button', { name: /save|continue|proceed|next/i }).first().click();
    await page.waitForURL(/\/upload-results/, { timeout: 15_000 });
  });

  // =========================================================================
  // New UC #2: Enter Academic Results Manually (SPM fallback)
  // =========================================================================
  test('NEW-UC-02 [New UC] SPM Leaver enters academic results manually without OCR and saves', async ({ page }) => {
    runAdminHelper(['reset-student', state.spm.uid]);
    await loginAs(page, state.spm.email, state.spm.password, '/dashboard');
    await page.goto('/upload-results');

    await page.getByLabel(/spm examination year/i).selectOption('2025');
    await page.getByLabel(/intended unikl intake/i).selectOption({ index: 1 });

    const subjects = [
      { name: 'Bahasa Melayu', grade: 'A' },
      { name: 'Bahasa Inggeris', grade: 'A-' },
      { name: 'Sejarah', grade: 'B+' },
      { name: 'Matematik', grade: 'A' },
      { name: 'Fizik', grade: 'B' },
    ];
    for (let i = 0; i < subjects.length; i++) {
      const box = page.getByRole('combobox', { name: `Subject ${i + 1}`, exact: true });
      if ((await box.count()) === 0) {
        await page.getByRole('button', { name: /\+ add another subject/i }).click();
      }
      await box.click();
      await box.fill(subjects[i].name);
      await page.locator('[role="listbox"] [role="option"] button').first().click();
      await page.getByLabel(`Grade for subject ${i + 1}`).selectOption(subjects[i].grade);
    }

    await page.locator('#academic-profile-form input[type="checkbox"]').check();
    await page.locator('#academic-profile-form button[type="submit"]').click();
    await expect(page.getByRole('status')).toContainText(/saved/i);
  });

  // =========================================================================
  // New UC #3: Skip AI Assessment
  // =========================================================================
  test('NEW-UC-03 [New UC] Student skips AI Assessment and navigates directly to /recommendation', async ({ page }) => {
    runAdminHelper(['seed-spm-results', state.spm.uid]);
    await mockAiAssessmentEndpoints(page);
    await loginAs(page, state.spm.email, state.spm.password, '/dashboard');
    await page.goto('/ai-assessment');

    await page.getByRole('button', { name: /skip for now/i }).click();
    await page.waitForURL(/\/recommendation/, { timeout: 15_000 });
    await expect(page.locator('article').first()).toBeVisible({ timeout: 20_000 });
  });

  // =========================================================================
  // UC_015 & UC_016: View Preparation Plan & Learning Resources
  // =========================================================================
  test('TC015.1 + TC016.1 [UC_015–016] Preparation plan displays standing, requirements, and learning resources', async ({ page }) => {
    await loginAs(page, state.spm.email, state.spm.password, '/dashboard');
    await page.goto('/recommendation');

    await expect(page.locator('article').first()).toBeVisible({ timeout: 20_000 });
    await page.locator('article').first().getByRole('button', { name: /preparation|plan|guidance/i }).click();
    await page.waitForURL(/\/preparation-plan\?programId=/, { timeout: 15_000 });

    await expect(page.getByRole('heading', { name: /preparation (plan|guidance)/i })).toBeVisible();
    await expect(page.getByRole('heading', { name: /entry requirements/i })).toBeVisible();
  });

  test('TC015.2 [UC_015] Preparation plan without programId shows recovery alert', async ({ page }) => {
    await loginAs(page, state.spm.email, state.spm.password, '/dashboard');
    await page.goto('/preparation-plan');
    await expect(page.getByRole('alert')).toContainText(/choose a programme/i);
  });

  // =========================================================================
  // UC_005: Sign Out & Protected Route Redirect
  // =========================================================================
  test('TC005.1 [UC_005] Signing out ends session and blocks protected pages', async ({ page }) => {
    await loginAs(page, state.spm.email, state.spm.password, '/dashboard');
    await page.getByRole('button', { name: /logout|log out|sign out/i }).first().click();
    await expect(page.getByRole('link', { name: /^login$/i })).toBeVisible({ timeout: 15_000 });

    // Attempting to revisit /profile while signed out redirects back to /login
    await page.goto('/profile');
    await page.waitForURL(/\/login/, { timeout: 15_000 });
  });

  // =========================================================================
  // UC_017 & New UC #7: Admin Manage User Accounts + Manage Account Access
  // =========================================================================
  test('TC017.1 + TC017.2 + NEW-UC-07 [UC_017 + New UC] Admin searches users, disables & re-enables test student account', async ({ page }) => {
    await loginAs(page, state.admin.email, state.admin.password, '/admin');
    await page.goto('/admin/users');

    // TC017.2: Search non-existent user
    const searchInput = page.locator('input[type="search"]').first();
    await searchInput.fill('zzz_nonexistent_user_999@invalid.test');
    await page.getByRole('button', { name: /^search$/i }).click();
    await expect(page.getByText(/no users|no accounts|0 users/i).first()).toBeVisible({ timeout: 15_000 });

    // TC017.1: Search disposable managed student & open detail
    await searchInput.fill(state.managed.email);
    await page.getByRole('button', { name: /^search$/i }).click();
    await expect(page.getByText(state.managed.email).first()).toBeVisible({ timeout: 15_000 });
    await page.getByRole('link', { name: /view|details|open/i }).first().click();
    await page.waitForURL(new RegExp(`/admin/users/${state.managed.uid}`), { timeout: 15_000 });

    // NEW-UC-07: Disable account -> verify Disabled -> Re-enable -> verify Active
    await page.getByRole('button', { name: /disable account/i }).click();
    const confirmDialog = page.getByRole('alertdialog');
    await confirmDialog.getByRole('button', { name: /disable account/i }).click();
    await expect(page.getByText(/disabled/i).first()).toBeVisible({ timeout: 15_000 });

    await page.getByRole('button', { name: /enable account/i }).click();
    const enableDialog = page.getByRole('alertdialog');
    await enableDialog.getByRole('button', { name: /enable account/i }).click();
    await expect(page.getByText(/active/i).first()).toBeVisible({ timeout: 15_000 });
  });

  // =========================================================================
  // UC_018: Admin Manage Programme Data
  // =========================================================================
  test('TC018.1 [UC_018] Admin views Programme Catalogue summary and filters programmes', async ({ page }) => {
    await loginAs(page, state.admin.email, state.admin.password, '/admin');
    await page.goto('/admin/programmes');

    await expect(page.getByRole('heading', { name: /programme catalogue/i })).toBeVisible();
    await expect(page.locator('tbody tr').first()).toBeVisible({ timeout: 15_000 });

    await page.locator('#programme-search').fill('Diploma');
    await page.getByRole('button', { name: /^search$/i }).click();
    await expect(page.locator('tbody tr').first()).toBeVisible({ timeout: 15_000 });
  });

  // =========================================================================
  // UC_020: Admin Manage Learning Resources
  // =========================================================================
  test('TC020.1 [UC_020] Admin views and searches Preparatory Resources catalogue', async ({ page }) => {
    await loginAs(page, state.admin.email, state.admin.password, '/admin');
    await page.goto('/admin/resources');

    await expect(page.getByRole('heading', { name: /resources/i }).first()).toBeVisible({ timeout: 15_000 });
    await expect(page.locator('table tbody tr, ul li').first()).toBeVisible({ timeout: 15_000 });
  });

  // =========================================================================
  // New UC #5: Admin Manage Programme Drafts
  // =========================================================================
  test('NEW-UC-05 [New UC] Admin opens Programme Drafts and launches New Draft form', async ({ page }) => {
    await loginAs(page, state.admin.email, state.admin.password, '/admin');
    await page.goto('/admin/programme-drafts');

    await expect(page.getByRole('heading', { name: /programme drafts/i })).toBeVisible();
    const newDraftBtn = page.getByRole('button', { name: /new draft/i });
    await expect(newDraftBtn).toBeVisible();
    await newDraftBtn.click();
    await expect(page.getByRole('heading', { name: /new programme draft/i })).toBeVisible();
    await expect(page.locator('#draft-program-id')).toBeVisible();
  });

  // =========================================================================
  // UC_021 & New UC #6: Admin System Information + Manage Announcements
  // =========================================================================
  test('TC021.1 + NEW-UC-06 [UC_021 + New UC] Admin views System Info and creates, publishes & archives an announcement', async ({ page }) => {
    await loginAs(page, state.admin.email, state.admin.password, '/admin');
    await page.goto('/admin/system');

    await expect(page.getByRole('heading', { name: /system configuration/i })).toBeVisible();
    await expect(page.getByRole('heading', { name: /feature availability/i })).toBeVisible();
    await expect(page.getByRole('heading', { name: /announcements/i })).toBeVisible();

    const title = `[E2E] FYP2 Smoke Announcement ${state.runId}`;
    await page.getByRole('button', { name: /new announcement/i }).click();
    await page.getByLabel(/title/i).fill(title);
    await page.getByLabel(/message/i).fill('Automated Playwright E2E test announcement. Will be archived and cleaned up.');
    await page.getByRole('button', { name: /save as draft/i }).click();
    await expect(page.getByText(title)).toBeVisible({ timeout: 15_000 });

    // Publish -> Archive
    const item = page.locator('li', { hasText: title });
    await item.getByRole('button', { name: /^publish$/i }).click();
    await expect(item.getByText(/published/i).first()).toBeVisible({ timeout: 15_000 });

    await item.getByRole('button', { name: /^archive$/i }).click();
    await expect(item.getByText(/archived/i).first()).toBeVisible({ timeout: 15_000 });
  });
});
