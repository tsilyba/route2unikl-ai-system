// frontend/src/pages/user/progressWrites.test.js — node --test src/pages/user/progressWrites.test.js
//
// M6-4 LOGIC-02: viewing the Recommendations or Preparation Plan page never marks an activity as completed.
// M6-4 LOGIC-01: every journey-step write goes through the transactional recordJourneyProgress (utils/journeyProgress.js),
// which never lowers the reached step. Its behaviour is tested in utils/journeyProgress.test.js and against the Firestore
// emulator (firestore-tests, section 20); these are source-level checks of how the pages call it (the repository's
// frontend tests run without a browser, Firebase or React renderer).
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const SRC = join(fileURLToPath(new URL('.', import.meta.url)), '..', '..');
// Code only: `//` line comments (which may name the flag to explain it) are removed before checking.
const code = (text) => text.split(/\r?\n/).map((line) => line.replace(/^\s*\/\/.*$/, '')).join('\n');
const read = (...parts) => code(readFileSync(join(SRC, ...parts), 'utf8'));
const PLAN = read('pages', 'user', 'PreparationPlan.jsx');
const RECOMMENDATION = read('pages', 'user', 'Recommendation.jsx');
const ASSESSMENT = read('pages', 'user', 'DummyAI.jsx');
const INTERESTS = read('pages', 'user', 'ProfileIngestion.jsx');

// Every progress call: [step, fields or null].
const progressCalls = (text) => [...text.matchAll(
  /recordJourneyProgress\(\{ db, doc, runTransaction \}, user\.uid, JOURNEY_STEP\.([A-Z_]+)(?:,\s*(\{[^}]*\}))?\)/g,
)].map((m) => [m[1], m[2] ? m[2].replace(/\s+/g, ' ') : null]);
const directUserWrites = (text) => text.match(/(updateDoc|setDoc)\(doc\(db, 'users'/g) ?? [];

const sourceFiles = () => {
  const files = [];
  const walk = (dir) => {
    for (const entry of readdirSync(dir)) {
      const path = join(dir, entry);
      if (statSync(path).isDirectory()) walk(path);
      else if (/\.(js|jsx)$/.test(entry) && !entry.endsWith('.test.js')) files.push(path);
    }
  };
  walk(SRC);
  return files;
};

describe('Preparation Plan page (LOGIC-02, LOGIC-01)', () => {
  test('opening or refreshing the plan records only journey step 5, never completion', () => {
    assert.deepEqual(progressCalls(PLAN), [['PREPARATION_PLAN_OPENED', null]]);
    assert.deepEqual(directUserWrites(PLAN), []);
    assert.doesNotMatch(PLAN, /hasCompletedPreparationPlan\s*:/, 'the page never writes the completion flag');
  });

  test('the step is recorded only after the plan loaded, and never by a cancelled (StrictMode) run', () => {
    const fetchAt = PLAN.indexOf('await fetchPreparationPlan(programId)');
    const cancelledAt = PLAN.indexOf('if (cancelled) return;', fetchAt);
    const writeAt = PLAN.indexOf('recordJourneyProgress(');
    assert.ok(fetchAt > 0 && cancelledAt > fetchAt && writeAt > cancelledAt);
  });

  test('the Finish button only navigates (no write)', () => {
    assert.match(PLAN, /onClick=\{\(\) => navigate\('\/dashboard'\)\}[^>]*>Finish</);
    assert.equal(progressCalls(PLAN).length, 1);
  });
});

describe('Recommendations page (LOGIC-02, LOGIC-01)', () => {
  test('a successful view records "recommendations viewed" (step 4 only if higher); it never marks the plan completed', () => {
    assert.deepEqual(progressCalls(RECOMMENDATION), [['RECOMMENDATIONS_VIEWED', '{ hasViewedRecommendations: true }']]);
    assert.deepEqual(directUserWrites(RECOMMENDATION), []);
    assert.doesNotMatch(RECOMMENDATION, /hasCompletedPreparationPlan/);
    const fetchAt = RECOMMENDATION.indexOf('await fetchRecommendations()');
    const cancelledAt = RECOMMENDATION.indexOf('if (cancelled) return;', fetchAt);
    assert.ok(fetchAt > 0 && cancelledAt > fetchAt && RECOMMENDATION.indexOf('recordJourneyProgress(') > cancelledAt);
  });
});

describe('every journey-step writer is transactional and never lowers the step (LOGIC-01)', () => {
  test('the assessment records step 3 after a successful submission', () => {
    assert.deepEqual(progressCalls(ASSESSMENT), [['ASSESSMENT_COMPLETED', null]]);
    assert.deepEqual(directUserWrites(ASSESSMENT), []);
    const submitAt = ASSESSMENT.indexOf('await submitAssessment(');
    assert.ok(submitAt > 0 && ASSESSMENT.indexOf('recordJourneyProgress(') > submitAt);
  });

  test('choosing interests saves them and records step 2 only through the transaction', () => {
    assert.deepEqual(progressCalls(INTERESTS),
      [['INTERESTS_CHOSEN', '{ chosenInterests: selectedFields, hasCompletedProfile: true, updatedAt: new Date() }']]);
    assert.deepEqual(directUserWrites(INTERESTS), []);
  });

  test('no routed source file writes currentStep directly', () => {
    // src/pages/Register.jsx is an unused duplicate (not imported anywhere; docs/PROJECT_STATUS.md "Engineering").
    const unused = join('src', 'pages', 'Register.jsx');
    for (const file of sourceFiles()) {
      const text = code(readFileSync(file, 'utf8'));
      if (file.endsWith(unused)) {
        assert.ok(!sourceFiles().some((other) => code(readFileSync(other, 'utf8')).match(/from '(\.\.?\/)+(pages\/)?Register'/)));
        continue;
      }
      if (file.endsWith(join('utils', 'journeyProgress.js'))) continue;
      assert.doesNotMatch(text, /currentStep\s*:/, `${file} writes currentStep outside recordJourneyProgress`);
    }
  });
});

describe('no student page writes the plan-completion flag', () => {
  test('hasCompletedPreparationPlan is only read (admin pages), never written by the browser', () => {
    for (const file of sourceFiles()) {
      const text = code(readFileSync(file, 'utf8'));
      if (!text.includes('hasCompletedPreparationPlan')) continue;
      assert.ok(file.includes(join('pages', 'admin')), `${file} mentions the flag outside the admin pages`);
      assert.doesNotMatch(text, /(updateDoc|setDoc)\([^)]*hasCompletedPreparationPlan/, file);
    }
  });
});
