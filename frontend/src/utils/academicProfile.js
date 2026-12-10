// frontend/src/utils/academicProfile.js
//
// Helpers for the student academic profile (Student Batch 1: M4-4B). Plain JavaScript, testable with:
//   node --test src/utils/academicProfile.test.js
//
// The browser checks are a usability aid only. The backend (PUT /api/me/academic-profile) validates every value again
// against the canonical SPM subject catalogue, computes readiness itself and is the only writer of results/{uid}.
// Subjects and grades come from GET /api/me/academic-reference: no subject mapping is duplicated here.

export const COMPULSORY_SUBJECT_IDS = Object.freeze(['BAHASA_MELAYU', 'BAHASA_INGGERIS', 'MATEMATIK', 'SEJARAH']);

const QUALIFICATION_LABELS = {
  SPM: 'SPM (Sijil Pelajaran Malaysia)', SPMV: 'SPMV', SVM: 'SVM (Sijil Vokasional Malaysia)',
  SKM: 'SKM (Sijil Kemahiran Malaysia)', STPM: 'STPM', STAM: 'STAM', O_LEVEL: 'O-Level', A_LEVEL: 'A-Level',
  MATRICULATION: 'Matriculation', CERTIFICATE: 'Certificate', DIPLOMA: 'Diploma', APEL: 'APEL',
  INTERNATIONAL: 'International qualification', OTHER: 'Other qualification',
};
export const qualificationLabel = (value) => QUALIFICATION_LABELS[value] ?? value;

const READINESS = {
  not_started: { tone: 'neutral', title: 'Not started', message: 'Enter your results and save them to begin.' },
  incomplete: { tone: 'warning', title: 'Incomplete', message: 'Some information is still missing. You can save now and complete it later.' },
  ready: { tone: 'success', title: 'Complete', message: 'Your results are complete enough to be assessed.' },
  unsupported_qualification: { tone: 'warning', title: 'Qualification not supported yet',
    message: 'Programme matching currently supports SPM results only. Your qualification is recorded, but grades are not assessed.' },
  unsupported_exam_year: { tone: 'warning', title: 'Examination year not supported',
    message: 'Programme matching covers SPM from 2021 onwards, when the current subject list began.' },
  needs_correction: { tone: 'error', title: 'Needs correction', message: 'Some saved results could not be read. Please check and save them again.' },
};
const SCHOOL_READY = { tone: 'success', title: 'Complete',
  message: 'Your current school grades are complete. They are used for predictive preparation guidance only, not as SPM results.' };
export const readinessInfo = (state, evidenceType = null) => (
  state === 'ready' && evidenceType === 'current_school_grades' ? SCHOOL_READY : READINESS[state] ?? READINESS.not_started);

export const EVIDENCE_LABELS = Object.freeze({
  actual_spm: 'SPM results (as you entered them)',
  current_school_grades: 'Current school grades (Form 4/5), for predictive guidance',
});

const CHECKS = {
  evidence_type: 'Results saved for your student type (save again to confirm)',
  qualification: 'Qualification is SPM',
  exam_year: 'SPM examination year is 2021 or later',
  results_entered: 'At least one subject entered',
  required_subjects: 'Bahasa Melayu and Sejarah entered',
  declaration: 'You confirmed that all your results are entered',
};
export const checkLabel = (code) => CHECKS[code] ?? code;

export const emptyRow = () => ({ subjectId: '', grade: '' });

export const defaultRows = () => COMPULSORY_SUBJECT_IDS.map((subjectId) => ({ subjectId, grade: '' }));

// Form state from a saved profile, or the default empty form.
export const formFromProfile = (profile) => (profile
  ? {
    qualification: profile.qualification ?? 'SPM',
    examYear: profile.exam_year ?? '',
    intake: profile.intended_intake ?? '',
    rows: profile.results.length ? profile.results.map((r) => ({ subjectId: r.subject_id, grade: r.grade })) : defaultRows(),
    declaration: profile.declaration_complete === true,
  }
  : { qualification: 'SPM', examYear: '', intake: '', rows: defaultRows(), declaration: false });

// Rows from reviewed text entries (legacy results or an OCR reading): matched subjects are pre-selected; anything
// unmatched keeps its original text and suggestions so the student can correct it. Nothing is guessed: a grade the
// server could not resolve (unclear, ambiguous or missing on the slip) is left empty and marked for correction.
export const rowsFromReview = (entries) => entries.map((entry) => ({
  subjectId: entry.subject_id ?? '',
  grade: entry.normalised_grade ?? '',
  originalText: entry.text,
  originalGrade: entry.grade,
  gradeUnresolved: entry.grade_needs_correction ?? !entry.normalised_grade,
  suggestions: entry.subject_id ? [] : entry.suggested_subject_ids ?? [],
}));

// A reviewed row (it has original text) counts even when empty, so it is never silently dropped: the student
// corrects it or removes it.
const isFilled = (row) => Boolean(row.subjectId || row.grade || row.originalText);

// Reviewed rows whose grade could not be read and has not been chosen yet. Confirmation waits for every one.
export const unresolvedGradeRows = (rows) => (rows ?? []).filter((row) => row.gradeUnresolved && !row.grade);

const readAs = (row) => (row.originalGrade ? ` (read as "${row.originalGrade}")` : '');

// Blocking problems (the server would refuse) and non-blocking notes (the profile can be saved but stays incomplete).
export const checkForm = (form, reference) => {
  const errors = [];
  const notes = [];
  const grades = [...(reference?.grades ?? []), reference?.absent_grade].filter(Boolean);
  const filled = form.rows.filter(isFilled);
  if (form.qualification !== 'SPM' && filled.length) {
    errors.push('Subject grades are recorded only for SPM. Remove them or choose SPM.');
  }
  if (filled.length > (reference?.max_results ?? 20)) errors.push(`You can enter at most ${reference?.max_results ?? 20} subjects.`);
  const seen = new Set();
  filled.forEach((row, index) => {
    const label = `Row ${index + 1}`;
    if (!row.subjectId) errors.push(`${label}: choose a subject from the list.`);
    if (!row.grade && row.gradeUnresolved && row.originalText) {
      errors.push(`${label}: the grade for "${row.originalText}" was not clear on the slip${readAs(row)}. Choose the grade shown on your slip, or remove the row.`);
    } else if (!row.grade) errors.push(`${label}: choose a grade.`);
    else if (!grades.includes(row.grade)) errors.push(`${label}: choose a grade from the list.`);
    if (row.subjectId && seen.has(row.subjectId)) errors.push(`${label}: this subject is already listed.`);
    seen.add(row.subjectId);
  });
  if (form.qualification === 'SPM') {
    for (const id of reference?.required_subject_ids ?? []) {
      if (!filled.some((row) => row.subjectId === id && row.grade)) {
        const name = reference?.subjects?.find((s) => s.id === id)?.name ?? id;
        notes.push(`${name} is required before your results are complete.`);
      }
    }
    if (!form.declaration) notes.push('Tick the confirmation when you have entered every subject.');
  }
  return { errors, notes };
};

export const buildPayload = (form, revision) => ({
  qualification: form.qualification,
  exam_year: form.examYear === '' || form.examYear === null ? null : Number(form.examYear),
  intended_intake: form.intake || null,
  results: form.qualification === 'SPM'
    ? form.rows.filter(isFilled).map((row) => ({ subject_id: row.subjectId, grade: row.grade }))
    : [],
  declaration_complete: form.declaration === true,
  expected_revision: revision ?? null,
});

// Subjects matching a search by name, approved alias or SPM code; already-chosen subjects are left out.
export const searchSubjects = (subjects, query, excludeIds = [], limit = 15) => {
  const needle = (query ?? '').trim().toLowerCase();
  const exclude = new Set(excludeIds);
  return (subjects ?? [])
    .filter((s) => !exclude.has(s.id))
    .filter((s) => !needle || s.name.toLowerCase().includes(needle)
      || s.aliases.some((a) => a.toLowerCase().includes(needle)) || s.codes.some((c) => c.includes(needle)))
    .slice(0, limit);
};

export const subjectNameFor = (subjects, id) => subjects?.find((s) => s.id === id)?.name ?? '';

// SPM leavers: past or present SPM years. Form 4/5: the present or a future (expected) SPM year.
export const examYearOptions = (reference, studentType = 'spm_leaver') => {
  const current = reference.current_year ?? new Date().getFullYear();
  const top = studentType === 'form_4_5' ? reference.exam_year.max : Math.min(reference.exam_year.max, current);
  const bottom = studentType === 'form_4_5' ? current : Math.max(reference.exam_year.min, reference.exam_year.supported_from - 6);
  const years = [];
  for (let y = top; y >= bottom; y -= 1) years.push(y);
  return years;
};

export const INTAKE_NOT_LISTED = 'NOT_YET_LISTED';
const intakeYear = (token) => (/^\d{4}-/.test(token ?? '') ? Number(token.slice(0, 4)) : null);

// Intake choices with the same calendar-year rule as the server: an intake in or before the SPM examination year
// cannot use that year's results. No official date is assumed.
export const intakeChoices = (reference, examYear) => (reference?.intake_tokens ?? []).map((value) => ({
  value,
  incompatible: examYear !== '' && examYear !== null && intakeYear(value) !== null && intakeYear(value) <= Number(examYear),
}));

const INTAKE_TONES = { not_selected: 'neutral', not_listed: 'neutral', possible: 'neutral', incompatible: 'error' };
export const intakeTone = (state) => INTAKE_TONES[state] ?? 'neutral';

// Comparable form contents (what would be sent), to detect unsaved changes.
export const formSignature = (form) => (form ? JSON.stringify(buildPayload(form, null)) : '');

// Why the student cannot continue to the AI assessment yet (null when they can).
export const continueBlocker = ({ dirty, conflict, saving, reviewingDraft, assessment }) => {
  if (saving) return 'Please wait until your results are saved.';
  if (conflict) return 'Your results were changed elsewhere. Reload the latest saved results first.';
  if (reviewingDraft) return 'Finish reviewing the result-slip reading (confirm or cancel) first.';
  if (dirty) return 'You have unsaved changes. Save your results first.';
  if (!assessment?.allowed) {
    if (assessment?.reason === 'intake_incompatible') return 'Choose an intake after your SPM year, or "Not listed yet", and save.';
    if (assessment?.reason === 'intake_not_selected') return 'Choose your intended intake (or "Not listed yet") and save.';
    return 'Complete your results and save them first.';
  }
  return null;
};

// What to show for a failed request.
export const describeProfileError = (error) => {
  if (error?.name === 'ApiAuthError') {
    return { title: error.status === 401 ? 'Please sign in again' : 'Not allowed', message: error.message, reasons: [], reload: false };
  }
  if (error instanceof TypeError) {
    return { title: "Can't reach the Route2UniKL server", message: 'Check your connection and try again. Nothing was saved.', reasons: [], reload: false };
  }
  const reasons = error?.reasons ?? [];
  switch (error?.code) {
    case 'VALIDATION_FAILED':
      return { title: 'Some entries are not valid', message: 'Nothing was saved. Please correct them and try again.', reasons, reload: false };
    case 'PROFILE_CHANGED':
      return { title: 'Your results were changed elsewhere', message: 'Nothing was saved. Reload the latest saved results, then make your changes again.', reasons, reload: true };
    case 'STUDENT_TYPE_UNKNOWN':
      return { title: 'Your student type is missing', message: 'Nothing was saved. Please sign in again or contact support.', reasons, reload: false };
    case 'OCR_DRAFT_NOT_FOUND':
    case 'OCR_DRAFT_EXPIRED':
      return { title: 'The result-slip reading is no longer available', message: 'Please enter your results instead.', reasons, reload: true };
    default:
      return { title: 'Something went wrong', message: 'Your results could not be saved right now. Please try again.', reasons, reload: false };
  }
};

export class AcademicProfileRequestError extends Error {
  constructor(status, code = null, reasons = []) {
    super(`Academic profile request failed (HTTP ${status})`);
    this.name = 'AcademicProfileRequestError';
    this.status = status;
    this.code = code;
    this.reasons = Array.isArray(reasons) ? reasons : [];
  }
}
