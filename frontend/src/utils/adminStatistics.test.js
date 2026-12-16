// frontend/src/utils/adminStatistics.test.js — node --test src/utils/adminStatistics.test.js
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { ASSESSMENT_TILES, assessmentKind, assessmentStatistics } from './adminStatistics.js';

// The `students` section exactly as GET /api/admin/dashboard returns it (shape recorded from the backend service on the
// local emulator during M5-2 UAT: one submitted demonstration session, no legacy record), with completed_genuine.
const RESPONSE_STUDENTS = {
  assessments: { completed: 1, completed_genuine: 0, completed_demonstration: 1, in_progress: 0, legacy_unverified: 0, other: 0 },
  by_journey_step: { 1: 0, 2: 1, 3: 0, 4: 1, 5: 0, not_recorded: 0 },
  by_student_type: { form_4_5: 1, other: 0, spm_leaver: 1 },
  profiles: 2,
  progress: { hasCompletedPreparationPlan: 1, hasCompletedProfile: 2, hasUploadedResults: 2, hasViewedRecommendations: 1 },
  results_records: { manual_entry: 2, other: 0, verified: 0 },
};

const values = (students) => Object.fromEntries(assessmentStatistics(students).map((t) => [t.key, t.value]));

test('the actual dashboard response maps to separate genuine, demonstration, in-progress and legacy counts', () => {
  assert.deepEqual(values(RESPONSE_STUDENTS),
    { completed_genuine: 0, completed_demonstration: 1, in_progress: 0, legacy_unverified: 0 });
  const labels = assessmentStatistics(RESPONSE_STUDENTS).map((t) => t.label);
  assert.deepEqual(labels, ASSESSMENT_TILES.map((t) => t.label));
  assert.match(labels[0], /server-scored/);
  assert.match(labels[1], /synthetic/);
  assert.match(labels[3], /not counted as completed/);
});

test('a genuine zero is 0; a missing section, field or an older response shape is unavailable (null), never 0', () => {
  assert.equal(values(RESPONSE_STUDENTS).completed_genuine, 0);
  for (const students of [null, undefined, {}, { assessments: null }, { assessment_records: 3 },
    { assessments: { completed_genuine: '1', completed_demonstration: -1, in_progress: 1.5 } }]) {
    const mapped = values(students);
    assert.ok(Object.values(mapped).every((v) => v === null || v === 0) && mapped.completed_genuine === null,
      JSON.stringify(students));
  }
});

test('legacy records are never added to the completed count', () => {
  const mapped = values({ assessments: { completed_genuine: 2, completed_demonstration: 1, in_progress: 0, legacy_unverified: 5 } });
  assert.deepEqual(mapped, { completed_genuine: 2, completed_demonstration: 1, in_progress: 0, legacy_unverified: 5 });
});

test('the user detail describes the same server-scored assessment consistently', () => {
  assert.equal(assessmentKind({ exists: true, demonstration: true }), 'Synthetic demonstration (local development only)');
  assert.equal(assessmentKind({ exists: true, demonstration: false }), 'Genuine (server-scored)');
  assert.equal(assessmentKind({ exists: false, legacy_record_unverified: true }), null);
});

test('the dashboard and the user detail render through these helpers (no stale field names)', () => {
  const dashboard = readFileSync(new URL('../pages/admin/AdminDashboard.jsx', import.meta.url), 'utf8');
  assert.match(dashboard, /assessmentStatistics\(students\)\.map/);
  assert.doesNotMatch(dashboard, /assessment_records|students\.assessments\./);
  const detail = readFileSync(new URL('../pages/admin/AdminUserDetail.jsx', import.meta.url), 'utf8');
  assert.match(detail, /assessmentKind\(assessment\)/);
  assert.match(detail, /user\.records\.assessment\b/);
  assert.doesNotMatch(detail, /records\.ai_assessment|question_count|is_demo_mode/);
});
