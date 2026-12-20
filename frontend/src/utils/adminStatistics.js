// frontend/src/utils/adminStatistics.js
//
// Admin Dashboard assessment statistics (M5-2 UAT correction; M6-2 legacy compatibility). Maps the backend's
// `students.assessments` object (GET /api/admin/dashboard; backend services/admin_dashboard_service._assessment_counts)
// to display tiles:
//
//   completed_genuine        submitted, server-scored sessions of the current schema with genuine questions
//   completed_demonstration  submitted current sessions with synthetic demonstration questions (local development only)
//   in_progress              started current sessions, not submitted
//   legacy_unverified        ai_assessments records that are not the server's own mirror (browser-written before M5-2),
//                            in place or archived: shown separately and NEVER counted as completed
//   legacy_sessions          assessment sessions of the pre-Batch-2 schema (in place or archived): history only,
//                            never current, never completed, never used for recommendations
//
// and `students.results_confirmation` to the results tiles (confirmed academic profiles versus legacy records awaiting
// the student's reconfirmation). A count is a non-negative integer; anything else (a missing section, a missing field,
// an older or newer response shape) is `null` and shown as "Not available" — never as 0. A genuine zero is shown as 0.

const count = (value) => (Number.isInteger(value) && value >= 0 ? value : null);

export const ASSESSMENT_TILES = Object.freeze([
  { key: 'completed_genuine', label: 'Assessments completed (server-scored)' },
  { key: 'completed_demonstration', label: 'Demonstration assessments (synthetic, local development only)' },
  { key: 'in_progress', label: 'Assessments in progress' },
  { key: 'legacy_unverified', label: 'Legacy assessment records (unverified, not counted as completed)' },
  { key: 'legacy_sessions', label: 'Legacy assessment sessions (earlier version, history only)' },
]);

export const RESULTS_TILES = Object.freeze([
  { key: 'confirmed_profile', label: 'Academic profiles confirmed by students' },
  { key: 'legacy_unconfirmed', label: 'Legacy results awaiting reconfirmation (not trusted)' },
]);

export const assessmentStatistics = (students) => {
  const assessments = students && typeof students === 'object' ? students.assessments : undefined;
  return ASSESSMENT_TILES.map(({ key, label }) => ({ key, label, value: count(assessments?.[key]) }));
};

export const resultsConfirmation = (students) => {
  const section = students && typeof students === 'object' ? students.results_confirmation : undefined;
  return RESULTS_TILES.map(({ key, label }) => ({ key, label, value: count(section?.[key]) }));
};

// Preparation plan (M6-4 LOGIC-02). The "Opened preparation plan" tile counts students whose journey step is at least
// 5 ("Preparation plan opened"). Step 5 is the highest journey step (firestore.rules allow integer steps 1-5 only) and
// the server counts only integer steps 1-5 per step, everything else (missing, non-integer, out of range) as
// `not_recorded`, so the step-5 count is exactly "currentStep >= 5" with malformed values excluded. It never uses the
// legacy users.hasCompletedPreparationPlan flag: before LOGIC-02 the plan page set that flag merely by loading, so its
// historical values do not show that anything was opened or completed. The release verifies no completion of
// preparation activities.
export const PREPARATION_PLAN_OPENED_LABEL = 'Opened preparation plan';
export const preparationPlanOpened = (students) => {
  const steps = students && typeof students === 'object' ? students.by_journey_step : undefined;
  return count(steps && typeof steps === 'object' ? steps['5'] : undefined);
};

// The admin user detail shows the legacy flag only with this qualified label, never as verified completion.
export const LEGACY_PLAN_FLAG_LABEL = 'Preparation plan flag (legacy; not verified completion)';

// The admin user detail: one consistent description of the server-scored assessment (records.assessment).
export const assessmentKind = (assessment) => {
  if (!assessment?.exists) return null;
  return assessment.demonstration === true
    ? 'Synthetic demonstration (local development only)'
    : 'Genuine (server-scored)';
};

// The admin user detail: legacy history notes (counts only; their contents are never shown).
export const legacyAssessmentNotes = (assessment) => {
  const notes = [];
  if (assessment?.legacy_record_unverified) {
    notes.push('A legacy assessment record written by the browser exists. It is unverified and is not counted as a completed assessment.');
  }
  const sessions = count(assessment?.legacy_sessions);
  if (sessions) {
    notes.push(`${sessions} assessment session${sessions === 1 ? '' : 's'} from an earlier version of the assessment ${sessions === 1 ? 'is' : 'are'} kept as history only and never used for recommendations.`);
  }
  const archived = count(assessment?.archived_legacy_records);
  if (archived) {
    notes.push(`${archived} earlier record${archived === 1 ? ' was' : 's were'} preserved in the account's private history when newer records replaced ${archived === 1 ? 'it' : 'them'}.`);
  }
  if (assessment?.legacy_archive_unreadable === true) {
    notes.push("The account's private history record could not be read. It is kept unchanged; workflows that would add to it are refused until it is repaired.");
  }
  return notes;
};
