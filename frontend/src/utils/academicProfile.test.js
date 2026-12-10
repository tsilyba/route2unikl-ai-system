// frontend/src/utils/academicProfile.test.js
//   node --test src/utils/academicProfile.test.js
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import {
  AcademicProfileRequestError,
  buildPayload,
  checkForm,
  continueBlocker,
  defaultRows,
  describeProfileError,
  examYearOptions,
  formFromProfile,
  formSignature,
  INTAKE_NOT_LISTED,
  intakeChoices,
  readinessInfo,
  rowsFromReview,
  searchSubjects,
  unresolvedGradeRows,
} from './academicProfile.js';

const REFERENCE = {
  grades: ['A+', 'A', 'A-', 'B+', 'B', 'C+', 'C', 'D', 'E', 'G'], absent_grade: 'TH', max_results: 20,
  required_subject_ids: ['BAHASA_MELAYU', 'SEJARAH'],
  subjects: [
    { id: 'BAHASA_MELAYU', name: 'Bahasa Melayu', aliases: ['BM', 'Malay Language'], codes: ['1103'] },
    { id: 'SEJARAH', name: 'Sejarah', aliases: ['History'], codes: ['1249'] },
    { id: 'MATEMATIK', name: 'Matematik', aliases: ['Mathematics'], codes: ['1449'] },
    { id: 'MATEMATIK_TAMBAHAN', name: 'Matematik Tambahan', aliases: ['Additional Mathematics'], codes: ['3472'] },
  ],
};

describe('form state and payload', () => {
  test('a new form starts with the compulsory subjects and no invented values', () => {
    const form = formFromProfile(null);
    assert.deepEqual(form.rows.map((r) => r.subjectId), ['BAHASA_MELAYU', 'BAHASA_INGGERIS', 'MATEMATIK', 'SEJARAH']);
    assert.equal(form.rows.every((r) => r.grade === ''), true);
    assert.deepEqual([form.examYear, form.intake, form.declaration], ['', '', false]);
    assert.equal(defaultRows().length, 4);
  });

  test('payload: only filled rows, numbers and nulls as the server expects', () => {
    const form = { qualification: 'SPM', examYear: '2025', intake: '', declaration: true,
      rows: [{ subjectId: 'MATEMATIK', grade: 'A' }, { subjectId: '', grade: '' }] };
    assert.deepEqual(buildPayload(form, 3), { qualification: 'SPM', exam_year: 2025, intended_intake: null,
      results: [{ subject_id: 'MATEMATIK', grade: 'A' }], declaration_complete: true, expected_revision: 3 });
    assert.deepEqual(buildPayload({ ...form, qualification: 'STPM' }, null).results, []);
  });

  test('a saved profile round-trips into the form', () => {
    const form = formFromProfile({ qualification: 'SPM', exam_year: 2024, intended_intake: '2027-JUL',
      results: [{ subject_id: 'SEJARAH', grade: 'B' }], declaration_complete: true });
    assert.deepEqual(form, { qualification: 'SPM', examYear: 2024, intake: '2027-JUL',
      rows: [{ subjectId: 'SEJARAH', grade: 'B' }], declaration: true });
  });
});

describe('checks', () => {
  test('duplicates, missing values and invalid grades block saving', () => {
    const form = { qualification: 'SPM', declaration: true, rows: [
      { subjectId: 'MATEMATIK', grade: 'A' }, { subjectId: 'MATEMATIK', grade: 'B' },
      { subjectId: '', grade: 'C' }, { subjectId: 'SEJARAH', grade: 'Z' }] };
    const { errors } = checkForm(form, REFERENCE);
    assert.ok(errors.some((e) => e.includes('already listed')));
    assert.ok(errors.some((e) => e.includes('choose a subject')));
    assert.ok(errors.some((e) => e.includes('grade from the list')));
  });

  test('missing BM or Sejarah and a missing declaration are notes, not errors (an incomplete profile can be saved)', () => {
    const { errors, notes } = checkForm({ qualification: 'SPM', declaration: false,
      rows: [{ subjectId: 'MATEMATIK', grade: 'TH' }] }, REFERENCE);
    assert.deepEqual(errors, []);
    assert.ok(notes.some((n) => n.includes('Bahasa Melayu')));
    assert.ok(notes.some((n) => n.includes('Sejarah')));
    assert.ok(notes.some((n) => n.includes('confirmation')));
  });

  test('grades are only recorded for SPM', () => {
    const { errors } = checkForm({ qualification: 'STPM', declaration: false,
      rows: [{ subjectId: 'MATEMATIK', grade: 'A' }] }, REFERENCE);
    assert.equal(errors.length, 1);
  });
});

describe('search and review', () => {
  test('subjects are found by name, alias or code; chosen subjects are excluded', () => {
    assert.deepEqual(searchSubjects(REFERENCE.subjects, 'additional').map((s) => s.id), ['MATEMATIK_TAMBAHAN']);
    assert.deepEqual(searchSubjects(REFERENCE.subjects, '1249').map((s) => s.id), ['SEJARAH']);
    assert.deepEqual(searchSubjects(REFERENCE.subjects, 'bm').map((s) => s.id), ['BAHASA_MELAYU']);
    assert.equal(searchSubjects(REFERENCE.subjects, 'matematik', ['MATEMATIK']).length, 1);
  });

  test('reviewed entries pre-select only matched subjects and keep the original text', () => {
    const rows = rowsFromReview([
      { text: 'BAHASA MELAYU', grade: 'A', subject_id: 'BAHASA_MELAYU', normalised_grade: 'A', suggested_subject_ids: [] },
      { text: 'PEND. ISLAM', grade: 'A', subject_id: null, normalised_grade: 'A', suggested_subject_ids: ['PENDIDIKAN_ISLAM'] },
      { text: 'FIZIK', grade: '??', subject_id: 'FIZIK', normalised_grade: null, suggested_subject_ids: [] },
    ]);
    assert.deepEqual(rows.map((r) => [r.subjectId, r.grade]), [['BAHASA_MELAYU', 'A'], ['', 'A'], ['FIZIK', '']]);
    assert.deepEqual(rows[1].suggestions, ['PENDIDIKAN_ISLAM']);
    assert.equal(rows[1].originalText, 'PEND. ISLAM');
    assert.deepEqual(rows.map((r) => r.gradeUnresolved), [false, false, true]);
  });

  test('unresolved OCR grades are never pre-filled, are counted, and block confirmation until corrected', () => {
    const rows = rowsFromReview([
      { text: 'BAHASA MELAYU', grade: 'A', subject_id: 'BAHASA_MELAYU', normalised_grade: 'A', grade_needs_correction: false, suggested_subject_ids: [] },
      { text: 'MATEMATIK', grade: 'A/B', subject_id: 'MATEMATIK', normalised_grade: null, grade_needs_correction: true, suggested_subject_ids: [] },
      { text: 'SEJARAH', grade: 'B', subject_id: 'SEJARAH', normalised_grade: null, grade_needs_correction: true, suggested_subject_ids: [] },
    ]);
    assert.deepEqual(rows.map((r) => r.grade), ['A', '', '']);
    assert.equal(unresolvedGradeRows(rows).length, 2);
    const form = { qualification: 'SPM', examYear: 2025, intake: '', rows, declaration: true };
    const { errors } = checkForm(form, REFERENCE);
    assert.ok(errors.some((e) => e === 'Row 2: the grade for "MATEMATIK" was not clear on the slip (read as "A/B"). Choose the grade shown on your slip, or remove the row.'));
    assert.ok(errors.some((e) => e.startsWith('Row 3: the grade for "SEJARAH" was not clear')));
    const corrected = { ...form, rows: rows.map((r) => (r.grade ? r : { ...r, grade: 'B' })) };
    assert.equal(unresolvedGradeRows(corrected.rows).length, 0);
    assert.deepEqual(checkForm(corrected, REFERENCE).errors, []);
  });

  test('a reviewed row with nothing usable is not silently dropped', () => {
    const rows = rowsFromReview([{ text: 'XQZ', grade: '', subject_id: null, normalised_grade: null, grade_needs_correction: true, suggested_subject_ids: [] }]);
    const form = { qualification: 'SPM', examYear: 2025, intake: '', rows, declaration: true };
    assert.equal(checkForm(form, REFERENCE).errors.length, 2);
    assert.equal(buildPayload({ ...form, rows: [] }, 1).results.length, 0, 'removing the row is the other correction');
  });
});

describe('labels and errors', () => {
  test('readiness never claims eligibility', () => {
    assert.equal(readinessInfo('ready').title, 'Complete');
    assert.doesNotMatch(readinessInfo('ready').message, /eligible/i);
    assert.equal(readinessInfo('unknown').title, 'Not started');
  });

  test('errors say that nothing was saved', () => {
    assert.match(describeProfileError(new AcademicProfileRequestError(409, 'PROFILE_CHANGED')).message, /Nothing was saved/);
    const invalid = describeProfileError(new AcademicProfileRequestError(422, 'VALIDATION_FAILED', ['results[0]: unknown subject']));
    assert.deepEqual(invalid.reasons, ['results[0]: unknown subject']);
    assert.match(describeProfileError(new TypeError('fetch')).message, /Nothing was saved/);
  });
});

describe('UAT corrections: evidence, intake and navigation', () => {
  const ref = { ...REFERENCE, current_year: 2026, intake_tokens: ['2027-JAN-FEB', '2027-JUL', '2027-OCT'],
    exam_year: { min: 1990, supported_from: 2021, max: 2028 } };

  test('exam years: SPM leavers up to this year, Form 4/5 from this year on', () => {
    assert.deepEqual(examYearOptions(ref, 'form_4_5'), [2028, 2027, 2026]);
    const spm = examYearOptions(ref, 'spm_leaver');
    assert.equal(spm[0], 2026);
    assert.ok(!spm.includes(2027));
  });

  test('an intake in or before the SPM year is marked incompatible (UAT: SPM 2027 with July 2027)', () => {
    assert.deepEqual(intakeChoices(ref, 2027).map((i) => i.incompatible), [true, true, true]);
    assert.deepEqual(intakeChoices(ref, 2026).map((i) => i.incompatible), [false, false, false]);
    assert.deepEqual(intakeChoices(ref, '').map((i) => i.incompatible), [false, false, false]);
    assert.equal(INTAKE_NOT_LISTED, 'NOT_YET_LISTED');
  });

  test('continue is blocked for saving, conflicts, draft review, unsaved changes and the server gate', () => {
    const allowed = { allowed: true, reason: null };
    assert.equal(continueBlocker({ assessment: allowed }), null);
    assert.match(continueBlocker({ saving: true, assessment: allowed }), /wait/);
    assert.match(continueBlocker({ conflict: true, assessment: allowed }), /changed elsewhere/);
    assert.match(continueBlocker({ reviewingDraft: true, assessment: allowed }), /reading/);
    assert.match(continueBlocker({ dirty: true, assessment: allowed }), /unsaved/);
    assert.match(continueBlocker({ assessment: { allowed: false, reason: 'profile_not_ready' } }), /Complete/);
    assert.match(continueBlocker({ assessment: { allowed: false, reason: 'intake_incompatible' } }), /after your SPM year/);
    assert.ok(continueBlocker({ assessment: undefined }));
  });

  test('unsaved changes are detected from what would be sent', () => {
    const saved = formFromProfile({ qualification: 'SPM', exam_year: 2025, intended_intake: '2027-JUL',
      results: [{ subject_id: 'SEJARAH', grade: 'B' }], declaration_complete: true });
    assert.equal(formSignature(saved), formSignature({ ...saved }));
    assert.notEqual(formSignature(saved), formSignature({ ...saved, rows: [{ subjectId: 'SEJARAH', grade: 'A' }] }));
    assert.equal(formSignature(saved), formSignature({ ...saved, rows: [...saved.rows, { subjectId: '', grade: '' }] }));
  });

  test('school grades are never described as SPM results', () => {
    const school = readinessInfo('ready', 'current_school_grades');
    assert.match(school.message, /current school grades/);
    assert.match(school.message, /not as SPM results/);
    assert.doesNotMatch(school.message, /result slip/i);
  });
});
