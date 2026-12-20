// frontend/src/pages/user/progressWrites.test.js — node --test src/pages/user/progressWrites.test.js
//
// M6-4 LOGIC-02: viewing the Recommendations or Preparation Plan page never marks an activity as completed.
// Source-level checks (the repository's frontend tests run without a browser, Firebase or React renderer).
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

const updateCalls = (text) => [...text.matchAll(/updateDoc\(doc\(db, 'users', user\.uid\), (\{[^}]*\})\)/g)].map((m) => m[1]);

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

describe('Preparation Plan page (LOGIC-02)', () => {
  test('opening or refreshing the plan records only journey step 5, never completion', () => {
    assert.deepEqual(updateCalls(PLAN), ['{ currentStep: 5 }']);
    assert.doesNotMatch(PLAN, /hasCompletedPreparationPlan\s*:/, 'the page never writes the completion flag');
  });

  test('the step is recorded only after the plan loaded, and never by a cancelled (StrictMode) run', () => {
    const fetchAt = PLAN.indexOf('await fetchPreparationPlan(programId)');
    const cancelledAt = PLAN.indexOf('if (cancelled) return;', fetchAt);
    const writeAt = PLAN.indexOf('updateDoc(');
    assert.ok(fetchAt > 0 && cancelledAt > fetchAt && writeAt > cancelledAt);
  });

  test('the Finish button only navigates (no write)', () => {
    assert.match(PLAN, /onClick=\{\(\) => navigate\('\/dashboard'\)\}[^>]*>Finish</);
    assert.equal(updateCalls(PLAN).length, 1);
  });
});

describe('Recommendations page (LOGIC-02)', () => {
  test('a successful view records "recommendations viewed" only; it never marks the plan completed', () => {
    assert.deepEqual(updateCalls(RECOMMENDATION), ['{ currentStep: 4, hasViewedRecommendations: true }']);
    assert.doesNotMatch(RECOMMENDATION, /hasCompletedPreparationPlan/);
    const fetchAt = RECOMMENDATION.indexOf('await fetchRecommendations()');
    const cancelledAt = RECOMMENDATION.indexOf('if (cancelled) return;', fetchAt);
    assert.ok(fetchAt > 0 && cancelledAt > fetchAt && RECOMMENDATION.indexOf('updateDoc(') > cancelledAt);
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
