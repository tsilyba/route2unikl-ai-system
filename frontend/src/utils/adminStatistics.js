// frontend/src/utils/adminStatistics.js
//
// Admin Dashboard assessment statistics (M5-2 UAT correction). Maps the backend's `students.assessments` object
// (GET /api/admin/dashboard; backend services/admin_dashboard_service._assessment_counts) to display tiles:
//
//   completed_genuine        submitted, server-scored sessions with genuine questions
//   completed_demonstration  submitted sessions with synthetic demonstration questions (local development only)
//   in_progress              started, not submitted
//   legacy_unverified        ai_assessments records without a submitted server session (possibly browser-written
//                            before M5-2): shown separately and NEVER counted as completed
//
// A count is a non-negative integer; anything else (a missing section, a missing field, an older or newer response
// shape) is `null` and shown as "Not available" — never as 0. A genuine zero is shown as 0.

const count = (value) => (Number.isInteger(value) && value >= 0 ? value : null);

export const ASSESSMENT_TILES = Object.freeze([
  { key: 'completed_genuine', label: 'Assessments completed (server-scored)' },
  { key: 'completed_demonstration', label: 'Demonstration assessments (synthetic, local development only)' },
  { key: 'in_progress', label: 'Assessments in progress' },
  { key: 'legacy_unverified', label: 'Legacy assessment records (unverified, not counted as completed)' },
]);

export const assessmentStatistics = (students) => {
  const assessments = students && typeof students === 'object' ? students.assessments : undefined;
  return ASSESSMENT_TILES.map(({ key, label }) => ({ key, label, value: count(assessments?.[key]) }));
};

// The admin user detail: one consistent description of the server-scored assessment (records.assessment).
export const assessmentKind = (assessment) => {
  if (!assessment?.exists) return null;
  return assessment.demonstration === true
    ? 'Synthetic demonstration (local development only)'
    : 'Genuine (server-scored)';
};
