/**
 * Shared Playwright helpers and page.route() mocks for Route2UniKL E2E tests.
 * Ensures ZERO paid OpenAI or Google Cloud Vision calls during standard E2E runs.
 */

export async function ensureOcrConsent(page) {
  const readBtn = page.getByRole('button', { name: /read my result slip/i });
  const fileInput = page.getByLabel(/result slip image/i);
  await readBtn.or(fileInput).waitFor({ state: 'visible', timeout: 15_000 });
  if (await readBtn.isVisible()) {
    await readBtn.click();
    const dialog = page.getByRole('dialog');
    await dialog.getByRole('checkbox').check();
    await dialog.getByRole('button', { name: /agree and continue/i }).click();
    await fileInput.waitFor({ state: 'visible', timeout: 15_000 });
  }
  return fileInput;
}

export async function loginAs(page, email, password, expectedPath = '/dashboard') {
  page.removeAllListeners('dialog');
  page.on('dialog', async (dialog) => {
    await dialog.accept();
  });
  await page.goto('/login');
  await page.locator('#login-email').fill(email);
  await page.locator('#login-password').fill(password);
  await page.getByRole('button', { name: /log in/i }).click();
  await page.waitForURL((url) => url.pathname.startsWith(expectedPath), { timeout: 20_000 });
}

export function buildMockQuestions(count = 10) {
  return Array.from({ length: count }, (_, idx) => ({
    id: `q${idx + 1}`,
    field_key: idx < 4 ? 'general' : 'computing_ict',
    field_label: idx < 4 ? 'General Reasoning' : 'Computing & ICT',
    mqf_label: 'MQF Level 3–4',
    question: `Mock assessment question ${idx + 1}: Which option best solves this scenario?`,
    options: [
      `Option A for Q${idx + 1}`,
      `Option B for Q${idx + 1}`,
      `Option C for Q${idx + 1}`,
      `Option D for Q${idx + 1}`,
    ],
  }));
}

export function buildMockAssessmentSession({
  state = 'in_progress',
  fallbackUsed = false,
  providerName = 'openai',
  model = 'gpt-6-luna',
} = {}) {
  const questions = buildMockQuestions(10);
  const session = {
    session_id: `mock-session-${Date.now()}`,
    status: state,
    provider: fallbackUsed ? 'fallback' : providerName,
    model: fallbackUsed ? 'synthetic_fallback' : model,
    demonstration: false,
    fallback_used: fallbackUsed,
    questions,
    progress: { answers: Array(10).fill(null), revision: 0 },
    missing_fields: [],
  };
  if (state === 'submitted') {
    session.result = {
      areas: [
        {
          key: 'general',
          label: 'General Reasoning',
          kind: 'general',
          percent: 80,
          insight: 'Strong logical and analytical reasoning across everyday problem solving.',
        },
        {
          key: 'computing_ict',
          label: 'Computing & ICT',
          kind: 'field',
          percent: 85,
          insight: 'Well suited for computing, software engineering, and IT programmes.',
        },
      ],
    };
  }
  return {
    state,
    provider: { configured: true, name: providerName, model, demonstration: false },
    notice: fallbackUsed
      ? 'The AI question service is temporarily unavailable, so Route2UniKL loaded the built-in backup questions so you can continue.'
      : 'Your assessment is scored on the server and used alongside your confirmed results.',
    session,
  };
}

/**
 * Installs deterministic page.route() mocks for AI Assessment endpoints
 * so zero OpenAI API calls are made.
 */
export async function mockAiAssessmentEndpoints(page, { fallbackUsed = false, startErrorStatus = null } = {}) {
  let currentView = {
    state: 'not_started',
    provider: { configured: true, name: 'openai', model: 'gpt-6-luna', demonstration: false },
    notice: 'Your assessment is scored on the server and used alongside your confirmed results.',
    session: null,
  };
  let revision = 0;

  await page.route('**/api/assessment/current', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(currentView),
    });
  });

  await page.route('**/api/assessment/start', async (route) => {
    if (startErrorStatus) {
      await route.fulfill({
        status: startErrorStatus,
        contentType: 'application/json',
        body: JSON.stringify({
          detail: {
            code: 'ASSESSMENT_PROVIDER_UNAVAILABLE',
            message: 'AI assessment service temporarily unavailable.',
          },
        }),
      });
      return;
    }
    revision = 0;
    currentView = buildMockAssessmentSession({ state: 'in_progress', fallbackUsed });
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(currentView),
    });
  });

  await page.route('**/api/assessment/progress', async (route) => {
    revision += 1;
    const body = route.request().postDataJSON() || {};
    if (currentView.session) {
      currentView.session.progress = {
        answers: body.answers ?? Array(10).fill(null),
        revision,
      };
    }
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ progress: { answers: body.answers ?? [], revision } }),
    });
  });

  await page.route('**/api/assessment/submit', async (route) => {
    currentView = buildMockAssessmentSession({ state: 'submitted', fallbackUsed });
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(currentView),
    });
  });
}

/**
 * Installs deterministic page.route() mock for POST /api/me/ocr/result-slip
 * so zero Google Cloud Vision / OpenAI calls are made.
 */
export async function mockOcrUploadEndpoint(page, { mode = 'clear' } = {}) {
  await page.route('**/api/me/ocr/result-slip', async (route) => {
    if (mode === 'error') {
      await route.fulfill({
        status: 503,
        contentType: 'application/json',
        body: JSON.stringify({
          detail: {
            code: 'OCR_PROVIDER_UNAVAILABLE',
            message: 'OCR service could not read the slip right now. Please enter your results manually.',
          },
        }),
      });
      return;
    }

    if (mode === 'lowres') {
      await route.fulfill({
        status: 422,
        contentType: 'application/json',
        body: JSON.stringify({
          detail: {
            code: 'OCR_IMAGE_TOO_SMALL',
            message: 'The image resolution is too low to read clearly. Please upload a clearer photo (at least 300x300 px).',
          },
        }),
      });
      return;
    }

    const entries =
      mode === 'incomplete'
        ? [
            { text: 'BAHASA MELAYU', subject_id: 'BAHASA_MELAYU', grade: 'A', normalised_grade: 'A', grade_needs_correction: false, suggested_subject_ids: [] },
            { text: 'BAHASA INGGERIS', subject_id: 'BAHASA_INGGERIS', grade: 'A-', normalised_grade: 'A-', grade_needs_correction: false, suggested_subject_ids: [] },
            { text: 'SEJARAH', subject_id: 'SEJARAH', grade: 'B+', normalised_grade: 'B+', grade_needs_correction: false, suggested_subject_ids: [] },
            { text: 'MATEMATIK', subject_id: 'MATEMATIK', grade: '?', normalised_grade: '', grade_needs_correction: true, suggested_subject_ids: [] },
          ]
        : [
            { text: 'BAHASA MELAYU', subject_id: 'BAHASA_MELAYU', grade: 'A', normalised_grade: 'A', grade_needs_correction: false, suggested_subject_ids: [] },
            { text: 'BAHASA INGGERIS', subject_id: 'BAHASA_INGGERIS', grade: 'A-', normalised_grade: 'A-', grade_needs_correction: false, suggested_subject_ids: [] },
            { text: 'SEJARAH', subject_id: 'SEJARAH', grade: 'B+', normalised_grade: 'B+', grade_needs_correction: false, suggested_subject_ids: [] },
            { text: 'MATEMATIK', subject_id: 'MATEMATIK', grade: 'A', normalised_grade: 'A', grade_needs_correction: false, suggested_subject_ids: [] },
            { text: 'MATEMATIK TAMBAHAN', subject_id: 'MATEMATIK_TAMBAHAN', grade: 'B+', normalised_grade: 'B+', grade_needs_correction: false, suggested_subject_ids: [] },
          ];

    const unclearCount = entries.filter((e) => e.grade_needs_correction).length;

    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        profile: null,
        legacy_results: null,
        ocr_draft: {
          status: 'ocr_unconfirmed',
          origin: 'provider',
          expired: false,
          grades_needing_correction: unclearCount,
          entries,
        },
        readiness: {
          state: 'missing',
          ready: false,
          evidence_type: 'actual_spm',
          checks: [],
          notice: 'Review and confirm your extracted results to save them.',
          intake: { state: 'missing', message: 'Choose an intended UniKL intake.' },
          assessment: { allowed: false, reason: 'Save and confirm your results first.' },
        },
      }),
    });
  });

  await page.route('**/api/me/academic-profile/ocr-draft/confirm', async (route) => {
    const body = route.request().postDataJSON() || {};
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        profile: {
          qualification: body.qualification || 'SPM',
          exam_year: body.exam_year || 2025,
          intended_intake: body.intended_intake || '2027_07',
          results: body.results || [],
          declaration_complete: Boolean(body.declaration_complete),
          source: 'ocr_confirmed',
          revision: 1,
        },
        legacy_results: null,
        ocr_draft: null,
        readiness: {
          state: 'ready',
          ready: true,
          evidence_type: 'actual_spm',
          checks: [
            { code: 'qualification', ok: true },
            { code: 'subjects', ok: true },
            { code: 'declaration', ok: true },
          ],
          notice: 'Your results are ready for assessment and recommendations.',
          intake: { state: 'possible', message: 'Intended intake is after your SPM year.' },
          assessment: { allowed: true, reason: null },
        },
      }),
    });
  });
}
