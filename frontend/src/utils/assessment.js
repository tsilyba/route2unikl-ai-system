// frontend/src/utils/assessment.js
//
// Helpers for the server-owned AI assessment (Student Batch 2). Plain JavaScript, testable with:
//   node --test src/utils/assessment.test.js
//
// The browser never receives answer keys before submission, never scores answers and never sends a score: it sends
// one option index per question to POST /api/assessment/submit and shows the server's result.

export class AssessmentRequestError extends Error {
  constructor(status, code = null, message = null, detail = null) {
    super(message || `Assessment request failed (HTTP ${status})`);
    this.name = 'AssessmentRequestError';
    this.status = status;
    this.code = code;
    this.serverMessage = message;
    this.detail = detail;
  }
}

const MESSAGES = {
  ACADEMIC_PROFILE_NOT_READY: 'Complete and save your academic results, with a suitable intake, before the assessment.',
  ASSESSMENT_PROVIDER_NOT_CONFIGURED: 'The assessment is not available yet. Please try again later.',
  ASSESSMENT_PROVIDER_NOT_PERMITTED: 'The assessment is not available right now. Please try again later.',
  ASSESSMENT_PROVIDER_UNAVAILABLE: 'The questions could not be prepared right now. Please try again later.',
  ASSESSMENT_PROVIDER_INVALID_OUTPUT: 'The questions could not be prepared correctly. Please try again later.',
  ASSESSMENT_MODEL_MISMATCH: 'The questions could not be prepared correctly. Please try again later.',
  ASSESSMENT_RATE_LIMITED: 'You have started the assessment too many times today. Please try again tomorrow.',
  ASSESSMENT_SESSION_NOT_FOUND: 'This assessment was not found. Start the assessment again.',
  ASSESSMENT_SESSION_EXPIRED: 'This assessment has expired. Start a new one.',
  ASSESSMENT_ALREADY_SUBMITTED: 'This assessment has already been submitted.',
  ASSESSMENT_ANSWERS_INVALID: 'Answer every question before submitting.',
  ASSESSMENT_SESSION_CHANGED: 'Your assessment changed in another window. Reload the page.',
  ASSESSMENT_PROGRESS_STALE: 'Your answers were changed in another window. The latest saved answers are shown.',
  STUDENT_RECORDS_UNAVAILABLE: 'Your saved information could not be read right now. Please try again later.',
};

// What to show for a failed request (never replaced by fallback questions).
export const describeAssessmentError = (error) => {
  if (error?.name === 'AssessmentRequestError') {
    return MESSAGES[error.code] ?? error.serverMessage ?? 'The assessment request failed. Please try again later.';
  }
  if (error instanceof TypeError) return 'The Route2UniKL server could not be reached. Please try again later.';
  return 'The assessment request failed. Please try again later.';
};

// The states of GET /api/assessment/current that offer a Start button.
export const canStart = (view) => !view?.session || view.state === 'expired' || view.state === 'submitted';

export const isAnswered = (questions, answers) =>
  Array.isArray(questions) && questions.length > 0 &&
  questions.every((question, index) => Number.isInteger(answers?.[index]) &&
    answers[index] >= 0 && answers[index] < (question.options?.length ?? 0));

// The only submission body: the session ID and one option index per question, in question order.
// `revision` is the progress revision this tab last saw: the server refuses a submission from a stale tab.
export const submissionPayload = (session, answers, revision) => {
  if (!session?.session_id || !isAnswered(session.questions, answers)) {
    throw new Error('Every question needs exactly one answer.');
  }
  const payload = { session_id: session.session_id, answers: session.questions.map((_, index) => answers[index]) };
  return Number.isInteger(revision) ? { ...payload, revision } : payload;
};

// ------------------------------------------------------------------ progress (autosave)
const validOption = (question, value) => Number.isInteger(value) && value >= 0 && value < (question?.options?.length ?? 0);

// The saved selections from the server ({answers: [index | null], revision}) as this page's {questionIndex: option}.
export const answersFromProgress = (questions, progress) => {
  const answers = {};
  (Array.isArray(progress?.answers) ? progress.answers : []).forEach((value, index) => {
    if (index < (questions?.length ?? 0) && validOption(questions[index], value)) answers[index] = value;
  });
  return answers;
};

// The autosave body: the session ID, one option index or null per question, and the revision this tab last saw.
export const progressPayload = (session, answers, revision) => ({
  session_id: session.session_id,
  answers: session.questions.map((question, index) => (validOption(question, answers?.[index]) ? answers[index] : null)),
  revision,
});

// Where to resume after a refresh: the first unanswered question (the last question when all are answered).
export const resumeIndex = (questions, answers) => {
  if (!Array.isArray(questions) || questions.length === 0) return 0;
  const next = questions.findIndex((question, index) => !validOption(question, answers?.[index]));
  return next === -1 ? questions.length - 1 : next;
};

export const SAVE_MESSAGES = {
  saving: 'Saving...',
  saved: 'Answers saved',
  error: 'Not saved yet. Your answers are kept on this page.',
  stale: 'Your answers were changed in another window. The latest saved answers are shown.',
};

// ------------------------------------------------------------------ result (approved design: no overall score or marks)
// The server's result keeps the overall score and the marks for its own calculations; the student sees a percentage
// per area only.

// A short, factual note for one area: no pass/fail, no aptitude label, no conclusion beyond a few questions.
export const areaInsight = (label, score) => {
  if (typeof score !== 'number') return '';
  if (score >= 67) return `Most of your answers in ${label} were correct in this short set of questions.`;
  if (score >= 34) return `Your answers in ${label} were mixed. Reviewing its basics could help as you prepare.`;
  return `${label} may be worth revisiting as you prepare. Your preparation guidance suggests where to start.`;
};

// Performance by area: each assessed field, then general reasoning, with a percentage and a learning note.
export const performanceAreas = (result) => {
  if (!result) return [];
  const area = (label, part, kind) => ({
    label, kind, percent: Math.max(0, Math.min(100, Math.round(part.score))),
    insight: areaInsight(kind === 'general' ? 'general reasoning' : label, part.score),
  });
  const areas = Object.entries(result.fields ?? {})
    .filter(([, part]) => typeof part?.score === 'number')
    .map(([field, part]) => area(field, part, 'field'));
  if (typeof result.general?.score === 'number') areas.push(area('General reasoning', result.general, 'general'));
  return areas;
};

export const RESULT_CAVEAT = 'Each area had only a few questions, so these are early indications, not a measure of your ability.';
export const RESULT_USE = 'Your assessment result is one of three inputs, with your academic results and interests, used '
  + 'to order programmes whose published entry requirements you meet. It never decides eligibility or admission. It '
  + 'also helps point your preparation guidance to the areas worth reviewing.';

// Who prepared the questions, stated accurately (never a model that was not used).
export const sourceLabel = (session) => {
  if (!session) return '';
  if (session.demonstration) return 'Demonstration questions (local development only, not generated by AI)';
  const model = session.model_used ? ` (model: ${session.model_used})` : '';
  return `Questions prepared by ${session.provider_label ?? 'the configured provider'}${model}`;
};
