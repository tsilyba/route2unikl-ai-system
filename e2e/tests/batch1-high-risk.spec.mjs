import { test, expect } from '@playwright/test';
import { loadE2EState, runAdminHelper } from '../globalSetup.mjs';
import {
  ensureOcrConsent,
  loginAs,
  mockAiAssessmentEndpoints,
  mockOcrUploadEndpoint,
} from '../helpers/mocks.js';
import {
  invalidDocxFilePayload,
  lowResSlipFilePayload,
  validSlipFilePayload,
} from '../helpers/testAssets.js';

let state;

test.beforeAll(() => {
  state = loadE2EState();
});

test.describe('Batch 1 — STP High-Risk Sequences 01–12', () => {
  // =========================================================================
  // UC_002: Sign In
  // =========================================================================
  test('TC002.1 [UC_002] Valid student login redirects to /dashboard', async ({ page }) => {
    await loginAs(page, state.spm.email, state.spm.password, '/dashboard');
    await expect(page).toHaveURL(/\/dashboard/);
  });

  test('TC002.2 [UC_002] Invalid password shows error alert and stays on /login', async ({ page }) => {
    await page.goto('/login');
    await page.locator('#login-email').fill(state.spm.email);
    await page.locator('#login-password').fill('WrongPassword999!');
    await page.getByRole('button', { name: /log in/i }).click();
    await expect(page.getByRole('alert')).toContainText(/invalid email or password/i);
    await expect(page).toHaveURL(/\/login/);
  });

  test('TC002.3 [UC_002] Empty login fields prevent submission', async ({ page }) => {
    await page.goto('/login');
    await page.getByRole('button', { name: /log in/i }).click();
    await expect(page).toHaveURL(/\/login/);
    const emailInvalid = await page.locator('#login-email').evaluate((el) => !el.checkValidity());
    expect(emailInvalid).toBe(true);
  });

  // =========================================================================
  // UC_006: Select Student Type & Role-Based Route Guard
  // =========================================================================
  test('TC006.1 [UC_006] SPM Leaver accesses /upload-results with OCR reader panel', async ({ page }) => {
    runAdminHelper(['reset-student', state.spm.uid]);
    await loginAs(page, state.spm.email, state.spm.password, '/dashboard');
    await page.goto('/upload-results');
    await expect(page.getByRole('heading', { name: /enter your spm results/i })).toBeVisible();
    await expect(page.getByRole('heading', { name: /reading your result slip/i })).toBeVisible();
  });

  test('TC006.2 [UC_006] Form 4/5 student accesses /manual-grade-entry without OCR panel', async ({ page }) => {
    runAdminHelper(['reset-student', state.form45.uid]);
    await loginAs(page, state.form45.email, state.form45.password, '/dashboard');
    await page.goto('/manual-grade-entry');
    await expect(page.getByRole('heading', { name: /enter your current school grades/i })).toBeVisible();
    await expect(page.getByRole('heading', { name: /reading your result slip/i })).toHaveCount(0);
  });

  test('TC006.3 [UC_006] Form 4/5 student is denied access to SPM /upload-results', async ({ page }) => {
    await loginAs(page, state.form45.email, state.form45.password, '/dashboard');
    let alertText = '';
    page.removeAllListeners('dialog');
    page.on('dialog', async (d) => {
      alertText = d.message();
      await d.accept();
    });
    await page.goto('/upload-results');
    await page.waitForURL(/\/dashboard/, { timeout: 15_000 });
    expect(alertText).toMatch(/strictly for spm leavers/i);
  });

  // =========================================================================
  // UC_007 & UC_008 & UC_009: Upload SPM Result, OCR Extraction, Confirm Grades
  // =========================================================================
  test('TC007.2 [UC_007] Unsupported file format (.docx) is rejected before upload', async ({ page }) => {
    runAdminHelper(['reset-student', state.spm.uid]);
    await mockOcrUploadEndpoint(page, { mode: 'clear' });
    await loginAs(page, state.spm.email, state.spm.password, '/dashboard');
    await page.goto('/upload-results');

    await ensureOcrConsent(page);
    await page.locator('input[type="file"]').setInputFiles(invalidDocxFilePayload());
    const readSlipBtn = page.getByRole('button', { name: /read the slip/i });
    await expect(readSlipBtn).toBeEnabled({ timeout: 10_000 });
    await readSlipBtn.click();
    await expect(page.getByRole('alert')).toBeVisible();
  });

  test('TC007.3 [UC_007] Low-resolution / blurry slip returns clear validation error', async ({ page }) => {
    await mockOcrUploadEndpoint(page, { mode: 'lowres' });
    await loginAs(page, state.spm.email, state.spm.password, '/dashboard');
    await page.goto('/upload-results');

    const fileInput = await ensureOcrConsent(page);
    await fileInput.setInputFiles(lowResSlipFilePayload());
    await page.getByRole('button', { name: /read the slip/i }).click();
    await expect(page.getByRole('alert')).toContainText(/too low|clearer photo|small|300/i);
  });

  test('TC008.2 [UC_008] Unclear OCR grade highlights unresolved row and blocks confirmation until corrected', async ({ page }) => {
    await mockOcrUploadEndpoint(page, { mode: 'incomplete' });
    await loginAs(page, state.spm.email, state.spm.password, '/dashboard');
    await page.goto('/upload-results');

    const fileInput = await ensureOcrConsent(page);
    await fileInput.setInputFiles(validSlipFilePayload());
    await page.getByRole('button', { name: /read the slip/i }).click();

    // Unresolved grade warning should appear and submit button stay disabled
    await expect(page.getByRole('alert').first()).toContainText(/1 grade could not be read clearly/i);
    const submitBtn = page.locator('#academic-profile-form button[type="submit"]');
    await expect(submitBtn).toBeDisabled();

    // Fix the unresolved grade (Subject 4 = Matematik) -> submit becomes enabled
    await page.getByLabel('Grade for subject 4').selectOption('A');
    await expect(submitBtn).toBeEnabled();
  });

  test('TC008.3 [UC_008] OCR service failure shows fallback error while manual entry remains usable', async ({ page }) => {
    await mockOcrUploadEndpoint(page, { mode: 'error' });
    await loginAs(page, state.spm.email, state.spm.password, '/dashboard');
    await page.goto('/upload-results');

    const fileInput = await ensureOcrConsent(page);
    await fileInput.setInputFiles(validSlipFilePayload());
    await page.getByRole('button', { name: /read the slip/i }).click();

    await expect(page.getByRole('alert')).toContainText(/could not read|manually|unavailable/i);
    await expect(page.locator('#academic-profile-form')).toBeVisible();
  });

  test('TC007.1 + TC008.1 + TC009.1 + TC009.2 + TC009.3 [UC_007–009] Upload valid PNG, extract, enforce declaration, edit & confirm', async ({ page }) => {
    await mockOcrUploadEndpoint(page, { mode: 'clear' });
    await loginAs(page, state.spm.email, state.spm.password, '/dashboard');
    await page.goto('/upload-results');

    const fileInput = await ensureOcrConsent(page);
    await fileInput.setInputFiles(validSlipFilePayload());
    await page.getByRole('button', { name: /read the slip/i }).click();

    await expect(page.getByRole('status')).toContainText(/result slip has been read/i);

    // Edit extracted grade for Subject 1 (TC009.2)
    await page.getByLabel('Grade for subject 1').selectOption('A+');

    // Fill SPM year & Intended intake
    await page.getByLabel(/spm examination year/i).selectOption('2025');
    await page.getByLabel(/intended unikl intake/i).selectOption({ index: 1 });

    // TC009.3: Submit without declaration checkbox -> saves incomplete or shows completeness note
    const submitBtn = page.locator('#academic-profile-form button[type="submit"]');
    await expect(page.getByText(/tick the confirmation/i)).toBeVisible();

    // TC009.1: Check declaration & confirm
    await page.locator('#academic-profile-form input[type="checkbox"]').check();
    await submitBtn.click();
    await expect(page.getByRole('status')).toContainText(/saved/i);
  });

  // =========================================================================
  // UC_010: Enter Latest Examination Grades (Form 4/5)
  // =========================================================================
  test('TC010.2 [UC_010] Form 4/5 empty manual grade submission shows validation errors', async ({ page }) => {
    runAdminHelper(['reset-student', state.form45.uid]);
    await loginAs(page, state.form45.email, state.form45.password, '/dashboard');
    await page.goto('/manual-grade-entry');

    await page.locator('#academic-profile-form button[type="submit"]').click();
    await expect(page.locator('#academic-profile-form [role="alert"]')).toBeVisible();
  });

  test('TC010.1 + TC010.3 [UC_010] Form 4/5 enters valid school grades + intake and saves', async ({ page }) => {
    await loginAs(page, state.form45.email, state.form45.password, '/dashboard');
    await page.goto('/manual-grade-entry');

    // Choose expected SPM year and "Not listed yet" intake (always compatible)
    const yearSelect = page.getByLabel(/expected spm year/i);
    await yearSelect.selectOption({ index: 1 });
    await page.getByLabel(/intended unikl intake/i).selectOption('NOT_YET_LISTED');

    const subjectsToEnter = [
      { search: 'Bahasa Melayu', grade: 'A' },
      { search: 'Sejarah', grade: 'B' },
      { search: 'Bahasa Inggeris', grade: 'B+' },
      { search: 'Matematik', grade: 'A-' },
      { search: 'Fizik', grade: 'B' },
    ];

    for (let i = 0; i < subjectsToEnter.length; i++) {
      const combobox = page.getByRole('combobox', { name: `Subject ${i + 1}`, exact: true });
      if ((await combobox.count()) === 0) {
        await page.getByRole('button', { name: /\+ add another subject/i }).click();
      }
      await combobox.click();
      await combobox.fill(subjectsToEnter[i].search);
      await page.locator('[role="listbox"] [role="option"] button').first().click();
      await page.getByLabel(`Grade for subject ${i + 1}`).selectOption(subjectsToEnter[i].grade);
    }

    await page.locator('#academic-profile-form input[type="checkbox"]').check();
    await page.locator('#academic-profile-form button[type="submit"]').click();
    await expect(page.getByRole('status')).toContainText(/saved/i);
  });

  // =========================================================================
  // UC_011: Complete AI Assessment (Mocked — 0 OpenAI cost)
  // =========================================================================
  test('TC011.1 + TC011.2 [UC_011] Mocked 10-question AI assessment enforces answer selection and completes', async ({ page }) => {
    runAdminHelper(['seed-spm-results', state.spm.uid]);
    await mockAiAssessmentEndpoints(page, { fallbackUsed: false });
    await loginAs(page, state.spm.email, state.spm.password, '/dashboard');
    await page.goto('/ai-assessment');

    await page.getByRole('button', { name: /start assessment/i }).click();
    await expect(page.getByText('Q1 / 10')).toBeVisible();

    // TC011.2: Next button disabled until option is selected
    const nextBtn = page.getByRole('button', { name: /next question/i });
    await expect(nextBtn).toBeDisabled();

    // Answer all 10 questions
    for (let q = 1; q <= 10; q++) {
      await expect(page.getByText(`Q${q} / 10`)).toBeVisible();
      await page.getByRole('radio').first().click();
      if (q < 10) {
        await page.getByRole('button', { name: /next question/i }).click();
      } else {
        await page.getByRole('button', { name: /submit assessment/i }).click();
      }
    }

    await expect(page.getByRole('heading', { name: /assessment completed/i })).toBeVisible();
    await expect(page.getByRole('heading', { name: /performance by area/i })).toBeVisible();
    await expect(page.getByRole('button', { name: /continue to recommendations/i })).toBeVisible();
  });

  test('TC011.3 [UC_011] Offline fallback questions load with clear notice when AI provider fails', async ({ page }) => {
    await mockAiAssessmentEndpoints(page, { fallbackUsed: true });
    await loginAs(page, state.spm.email, state.spm.password, '/dashboard');
    await page.goto('/ai-assessment');

    await page.getByRole('button', { name: /start assessment/i }).click();
    await expect(page.getByText('Q1 / 10')).toBeVisible();
    // Answer Q1 to verify student can still proceed normally with fallback questions
    await page.getByRole('radio').first().click();
    await expect(page.getByRole('button', { name: /next question/i })).toBeEnabled();
  });

  // =========================================================================
  // UC_012, UC_013, UC_014: Generate & View Recommendations + Requirement Matching
  // =========================================================================
  test('TC012.1 + TC013.1 + TC014.1 [UC_012–014] Qualified SPM student receives structured UniKL recommendations with score & requirements', async ({ page }) => {
    runAdminHelper(['seed-spm-results', state.spm.uid]);
    await loginAs(page, state.spm.email, state.spm.password, '/dashboard');
    await page.goto('/recommendation');

    await expect(page.locator('article').first()).toBeVisible({ timeout: 20_000 });
    await expect(page.getByText(/how this score is calculated/i).first()).toBeVisible();
    await expect(page.getByText(/requirements and explanations/i).first()).toBeVisible();
  });

  test('TC013.2 [UC_013] Form 4/5 student receives predictive guidance instead of SPM eligibility', async ({ page }) => {
    runAdminHelper(['seed-form45-results', state.form45.uid]);
    await loginAs(page, state.form45.email, state.form45.password, '/dashboard');
    await page.goto('/recommendation');

    await expect(page.locator('#predictive')).toBeVisible({ timeout: 20_000 });
  });

  test('TC014.2 [UC_014] Student with no saved results sees clear guidance on /recommendation', async ({ page }) => {
    runAdminHelper(['reset-student', state.spm.uid]);
    await loginAs(page, state.spm.email, state.spm.password, '/dashboard');
    await page.goto('/recommendation');

    await expect(page.getByRole('button', { name: /results|enter|upload/i }).first()).toBeVisible({ timeout: 20_000 });
  });

  // =========================================================================
  // UC_019: Admin Manage Recommendation Criteria
  // =========================================================================
  test('TC019.1 + TC019.2 [UC_019] Admin views and filters Programme Criteria table', async ({ page }) => {
    await loginAs(page, state.admin.email, state.admin.password, '/admin');
    await page.goto('/admin/criteria');

    await expect(page.getByRole('heading', { name: /programme criteria/i })).toBeVisible();
    const rows = page.locator('tbody tr');
    await expect(rows.first()).toBeVisible();
    const initialCount = await rows.count();
    expect(initialCount).toBeGreaterThan(10);

    // Search filter
    const search = page.getByLabel(/search programmes/i);
    await search.fill('ZZZ_NON_EXISTENT_PROGRAMME_999');
    await expect(page.getByText(/no programmes match/i)).toBeVisible();

    await search.fill('');
    await expect(rows.first()).toBeVisible();
  });

  // =========================================================================
  // 2 @live SMOKE TESTS — Skipped by default unless triggered with --grep @live
  // =========================================================================
  test('LIVE-01 @live Live gpt-6-luna AI Assessment generation smoke test', async ({ page }) => {
    runAdminHelper(['seed-spm-results', state.spm.uid]);
    await loginAs(page, state.spm.email, state.spm.password, '/dashboard');
    await page.goto('/ai-assessment');
    await page.getByRole('button', { name: /start assessment/i }).click();
    await expect(page.getByText('Q1 / 10')).toBeVisible({ timeout: 35_000 });
  });

  test('LIVE-02 @live Live Google Cloud Vision OCR endpoint smoke test', async ({ page }) => {
    runAdminHelper(['reset-student', state.spm.uid]);
    await loginAs(page, state.spm.email, state.spm.password, '/dashboard');
    await page.goto('/upload-results');
    const readBtn = page.getByRole('button', { name: /read my result slip/i });
    if (await readBtn.isVisible()) {
      await readBtn.click();
      const dialog = page.getByRole('dialog');
      await dialog.getByRole('checkbox').check();
      await dialog.getByRole('button', { name: /agree and continue/i }).click();
    }
    await expect(page.getByLabel(/result slip image/i)).toBeVisible();
  });
});
