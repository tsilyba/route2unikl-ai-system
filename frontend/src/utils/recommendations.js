// frontend/src/utils/recommendations.js
//
// Presentation helpers for the structured recommendation response (GET /api/me/recommendations) and the personalised
// preparation plan (GET /api/me/preparation-plan). Plain JavaScript, testable with:
//   node --test src/utils/recommendations.test.js
//
// The backend is the only source of eligibility, ranking and scores. These helpers only describe what it returned:
// a score is always shown with its own maximum (60.67 / 70 stays 60.67 / 70), never rescaled to a percentage, and
// never described as an admission probability.

export class StudentApiError extends Error {
  constructor(status, code = null, message = null, detail = null) {
    super(message || `Request failed (HTTP ${status})`);
    this.name = 'StudentApiError';
    this.status = status;
    this.code = code;
    this.serverMessage = message;
    this.detail = detail;
  }
}

const ERRORS = {
  STRUCTURED_RECOMMENDATIONS_DISABLED: 'Programme recommendations are not available on this server yet.',
  ACADEMIC_PROFILE_NOT_READY: 'Complete, check and save your academic results first. A complete profile is not an eligibility decision.',
  STUDENT_RECORDS_UNAVAILABLE: 'Your saved information could not be read right now. Please try again later.',
  RECOMMENDATIONS_UNAVAILABLE: 'Programme information is temporarily unavailable. Please try again later.',
  PROGRAMME_NOT_AVAILABLE: 'This programme is not available. Choose a programme from your recommendations.',
};

export const describeStudentApiError = (error) => {
  if (error?.name === 'StudentApiError') {
    return ERRORS[error.code] ?? error.serverMessage ?? 'The request failed. Please try again later.';
  }
  if (error instanceof TypeError) return 'The Route2UniKL server could not be reached. Please try again later.';
  return 'The request failed. Please try again later.';
};

const number = (value) => (Number.isInteger(value) ? String(value) : String(Math.round(value * 100) / 100));

// ------------------------------------------------------------------ scores (never rescaled)
export const SCORE_NAME = 'Programme matching score';
export const COMPONENT_LABELS = { academic: 'Academic results', interest: 'Interest match', assessment: 'Assessment (this field)' };

export const scoreText = (score) => (score && typeof score.value === 'number' && typeof score.maximum === 'number'
  ? `${number(score.value)} / ${score.maximum}` : '—');

// Why the maximum is below 100: the missing components are named, never redistributed.
export const maximumNote = (score) => {
  if (!score || score.maximum === 100) return 'All three components were available.';
  const missing = (score.breakdown ?? []).filter((part) => !part.used).map((part) => COMPONENT_LABELS[part.component].toLowerCase());
  return `Out of ${score.maximum}, not 100: ${missing.join(' and ')} could not be compared for these programmes, so its weight is not counted (nothing is redistributed).`;
};

export const breakdownRows = (score) => (score?.breakdown ?? []).map((part) => ({
  component: part.component,
  label: COMPONENT_LABELS[part.component] ?? part.component,
  weight: `${Math.round(part.weight * 100)}%`,
  value: typeof part.value === 'number' ? number(part.value) : 'No evidence',
  points: part.used && typeof part.points === 'number' ? number(part.points) : 'Not counted',
  used: Boolean(part.used),
}));

export const rankLabel = (item) => {
  if (!Number.isInteger(item?.rank)) return item?.tied_at_cutoff ? 'Tied (not ranked)' : 'Not ranked';
  return item.tied ? `Joint #${item.rank}` : `#${item.rank}`;
};

export const RANKING_MESSAGES = {
  ranked: 'Ordered by your programme matching score, among the eligible programmes in your selected interests.',
  all_tied: 'Your evidence does not separate these programmes, so they are recommended equally.',
  single_candidate: 'Only one eligible programme matches your selected interests.',
  tied_at_top: 'More programmes share the highest matching score than fit in a top three, so none is placed above the others.',
  unranked: 'Your evidence does not separate these programmes, so they are listed without a ranking.',
  no_candidates: 'No programme in your selected interests meets the published requirements with your recorded results.',
};

const joinList = (items) => (items.length <= 1 ? items.join('')
  : `${items.slice(0, -1).join(', ')} and ${items[items.length - 1]}`);
const EVIDENCE_NAMES = { academic: 'your academic results', interest: 'your interest match', assessment: 'your assessment result' };

// Why the assessment is not part of the score, from the server's assessment status (never assumed).
const ASSESSMENT_NOT_INCLUDED = {
  stale: 'Your assessment is not included: it was taken for different interests. Retake it to include it.',
  demonstration_excluded: 'Your assessment is not included: demonstration questions are not used outside the local demonstration.',
  not_attempted: 'The assessment is not included: you have not completed one.',
  server_validated: 'Your assessment is not included: it did not give a result for every compared programme\'s field.',
};

// The evidence the matching score actually used for the compared programmes (ranking.components_used, from the
// server). The assessment is named as used only when it is in that list.
export const evidenceMessage = (ranking, assessment) => {
  const used = (ranking?.components_used ?? []).filter((name) => EVIDENCE_NAMES[name]);
  if (used.length === 0) return '';
  const parts = [`The matching score here uses ${joinList(used.map((name) => EVIDENCE_NAMES[name]))}.`];
  if (!used.includes('assessment')) {
    parts.push(ASSESSMENT_NOT_INCLUDED[assessment?.status] ?? 'The assessment is not included: no usable result is available.');
  } else if (ranking?.assessment_demonstration) {
    parts.push('The assessment part is a demonstration score (local development only).');
  }
  return parts.join(' ');
};

export const rankingMessage = (ranking, assessment) => [RANKING_MESSAGES[ranking?.status] ?? '',
  ranking?.status && ranking.status !== 'no_candidates' ? evidenceMessage(ranking, assessment) : '']
  .filter(Boolean).join(' ');

// ------------------------------------------------------------------ ties the backend did not split
// The backend never breaks a tie at the top-three limit. `tied_at_cutoff` marks the score group that crossed the limit
// (the top-score group when ranking.status is tied_at_top). An `unranked` ranking has no component that differs, so
// every programme in it has the same score. Any other unranked programme has a LOWER score and is listed separately.
const allEqual = (items) => items.length > 0 && items.every((item) => item.score?.value === items[0].score?.value
  && item.score?.maximum === items[0].score?.maximum);

export const splitUnranked = (response) => {
  const items = response?.unranked_eligible ?? [];
  const status = response?.ranking?.status;
  let tied = items.filter((item) => item.tied_at_cutoff);
  if (tied.length === 0 && status === 'unranked' && allEqual(items)) tied = items;
  const tiedIds = new Set(tied.map((item) => item.program_id));
  const position = status === 'ranked' ? 'next' : 'top';
  return {
    tied: allEqual(tied) ? tied : [], position,
    rest: allEqual(tied) ? items.filter((item) => !tiedIds.has(item.program_id)) : items,
  };
};

export const tiedMessage = ({ tied, position }, { assessmentUsed = false, interestsSelected = true } = {}) => {
  if (tied.length === 0) return '';
  const score = scoreText(tied[0].score);
  const where = position === 'next'
    ? `share the next matching score (${score}), more than the places left in the top three`
    : `${interestsSelected ? 'in your selected interests ' : ''}share the highest matching score (${score})`;
  const hint = assessmentUsed ? '' : ' Completing the assessment for your current interests may help separate them.';
  return `These ${tied.length} programmes ${where}. Your available evidence cannot tell them apart, so none is placed above the others; they are listed alphabetically.${hint}`;
};

// ------------------------------------------------------------------ evidence labels
export const claimLabel = (item) => (item?.claim === 'verified'
  ? 'Confirmed: meets the requirements confirmed for your intake'
  : 'Provisional: meets the published requirements, which are not yet confirmed for your intake');

export const claimTone = (item) => (item?.claim === 'verified' ? 'green' : 'amber');

const SHOWN_WITH_CLAIM = ['recommendations', 'unranked_eligible', 'explore_other_programmes', 'conditional_alternatives'];
export const provisionalCount = (response) => SHOWN_WITH_CLAIM
  .flatMap((name) => response?.[name] ?? []).filter((item) => item.claim && item.claim !== 'verified').length;

export const PROVISIONAL_NOTICE = 'Programmes marked “Provisional” meet the published UniKL requirements, but those '
  + 'requirements are not yet confirmed for your selected intake and may change. Programmes marked “Confirmed” are '
  + 'checked against requirements confirmed for your intake. Neither is an admission decision.';

// Per-card explanations without the points already stated once on the page (provisional status, ties, the
// demonstration label), so the same sentence is not repeated on every card.
const STATED_ONCE = new Set(['RULES_PROVISIONAL', 'INTAKE_PROVISIONAL_BASELINE', 'INTAKE_CONFIRMED', 'TIED',
  'TIED_AT_CUTOFF', 'NOT_RANKED', 'DEMONSTRATION_ASSESSMENT']);
export const cardExplanations = (item) => (item?.explanations ?? []).filter((reason) => !STATED_ONCE.has(reason.code));

export const interestLabel = (item) => {
  const value = item?.components?.interest;
  if (value === 100) return `In your selected interests (${item.interest_category})`;
  if (value === 0) return `Outside your selected interests (${item.interest_category ?? 'not mapped'})`;
  return 'No interest comparison (no interest selected, or the programme category is not mapped)';
};

export const assessmentLabel = (item, assessment) => {
  if (assessment?.status === 'stale') return 'Not used: your assessment was taken for different interests. Retake it to include it.';
  if (assessment?.status === 'demonstration_excluded') return 'Not used: demonstration questions are not used outside the local demonstration.';
  const value = item?.components?.assessment;
  if (typeof value !== 'number') return 'No assessment result for this field';
  const demo = item?.score?.assessment_demonstration ? ' (demonstration score)' : '';
  const used = item?.score?.used_for_ranking?.includes('assessment') ? '' : ' — not compared, because not every ranked programme has one';
  return `${number(value)}% in ${item.interest_category}${demo}${used}`;
};

const MONTHS = { JAN: 'January', FEB: 'February', MAR: 'March', APR: 'April', MAY: 'May', JUN: 'June', JUL: 'July',
  AUG: 'August', SEP: 'September', OCT: 'October', NOV: 'November', DEC: 'December' };

// A student-friendly name for an intake token ('2027-JUL' -> 'July 2027'). The token itself is unchanged and kept
// for reference; an unrecognised token is shown as it is.
export const intakeName = (token) => {
  if (token === 'NOT_YET_LISTED') return 'Not listed yet';
  if (!token) return 'Not selected';
  const match = /^(\d{4})-([A-Z]{3})$/.exec(token);
  return match && MONTHS[match[2]] ? `${MONTHS[match[2]]} ${match[1]}` : token;
};

export const intakeLabel = (intake) => {
  if (!intake) return '';
  const value = intake.intended;
  if (value === 'NOT_YET_LISTED') return 'Your intake is not listed yet: availability is not stated';
  if (!value) return 'No intake selected';
  const offered = { offered: 'offered', not_offered: 'not offered', unconfirmed: 'availability unconfirmed', not_checked: 'not checked' };
  return `${intakeName(value)} intake: ${offered[intake.availability] ?? intake.availability}`;
};

// ------------------------------------------------------------------ unmet requirements
export const unmetText = (unmet) => {
  if (!unmet) return '';
  if (unmet.kind === 'min_credits') return `At least ${unmet.required} SPM credits (you have ${unmet.achieved})`;
  if (unmet.kind === 'min_at_grade') return `At least ${unmet.required} subjects at ${unmet.min_grade} or better (you have ${unmet.achieved})`;
  return unmet.label || unmet.id || 'A published requirement';
};

// Why no programme could be recommended: the most common unmet requirements, counted (never guessed).
export const commonUnmet = (excluded, limit = 3) => {
  const counts = new Map();
  for (const item of excluded ?? []) {
    for (const unmet of item?.evaluation?.unmet_requirements ?? []) {
      const key = unmetText(unmet);
      counts.set(key, (counts.get(key) ?? 0) + 1);
    }
  }
  return [...counts.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).slice(0, limit)
    .map(([text, count]) => ({ text, count }));
};

// ------------------------------------------------------------------ sections (grouped)
export const SECTION_LABELS = {
  unranked_eligible: { title: 'Also eligible in your interests', note: 'These meet the published requirements and are in your selected interests, with lower matching scores than the programmes above. They are not ranked against each other.' },
  explore_other_programmes: { title: 'Explore other programmes', note: 'Your results meet their published requirements, but they are outside your selected interests. They are not ranked.' },
  conditional_alternatives: { title: 'Eligible with additional conditions', note: 'Your results meet the academic requirements, but other admission conditions (for example a medical check) apply.' },
  availability_unconfirmed: { title: 'Intake availability unconfirmed', note: 'The programme record does not list its intakes.' },
  applicability_review: { title: 'Requirements not established for your intake', note: 'The published requirements are not documented for your selected intake.' },
  admissions_review: { title: 'Admissions review', note: 'UniKL admissions would need to review your case. This is not an eligibility decision.' },
  more_information_needed: { title: 'More information needed', note: 'A missing or unclear result could change the outcome. Check your saved results.' },
  requirements_not_established: { title: 'Requirements not established yet', note: 'These programmes’ entry rules are incomplete, so no eligibility statement is made for anyone.' },
  other_routes: { title: 'Other entry routes', note: 'These programmes are entered with other qualifications, not directly with SPM results.' },
  excluded: { title: 'Requirements not met', note: 'Your recorded results do not meet the published academic requirements, or the programme is not offered for your intake.' },
};

export const SECTION_GROUPS = [
  { id: 'also', title: 'Other suitable options', lists: ['unranked_eligible', 'explore_other_programmes', 'conditional_alternatives'] },
  { id: 'check', title: 'Needs checking', lists: ['availability_unconfirmed', 'applicability_review', 'admissions_review', 'more_information_needed'] },
  { id: 'unavailable', title: 'Not assessed for you', lists: ['requirements_not_established', 'other_routes'] },
  { id: 'unmet', title: 'Requirements not met', lists: ['excluded'] },
];

// Tied top-score programmes are shown prominently with the recommendations (splitUnranked), not in these groups.
export const groupedSections = (response) => {
  const { rest } = splitUnranked(response);
  return SECTION_GROUPS.map((group) => ({
    ...group,
    sections: group.lists.map((name) => ({ name, ...SECTION_LABELS[name],
      items: name === 'unranked_eligible' ? rest : response?.[name] ?? [] }))
      .filter((section) => section.items.length > 0),
  })).filter((group) => group.sections.length > 0);
};

// Lists whose academic requirements are met by the recorded results get a preparation PLAN; every other list
// (unmet, uncertain or not established) gets preparation GUIDANCE, which is not an eligibility decision.
const SUITABLE_LISTS = new Set(['recommendations', 'unranked_eligible', 'explore_other_programmes', 'conditional_alternatives']);
export const isSuitableList = (name) => SUITABLE_LISTS.has(name);
export const planActionLabel = (name) => (isSuitableList(name) ? 'View preparation plan' : 'View preparation guidance');

export const hasPositiveOutcome = (response) => ['recommendations', 'unranked_eligible', 'explore_other_programmes',
  'conditional_alternatives'].some((name) => (response?.[name] ?? []).length > 0);

// ------------------------------------------------------------------ Form 4/5 predictive guidance
export const GUIDANCE_LABELS = {
  on_track: 'On track for the published minimum',
  on_track_with_conditions: 'On track, with additional conditions',
  below_published_minimum: 'Below the published minimum at the moment',
  more_information_needed: 'More information needed',
  admissions_review: 'Would need admissions review',
  requirements_not_established: 'Requirements not established yet',
  other_routes: 'Entered through other qualifications',
};

export const guidanceGroups = (guidance) => {
  const order = Object.keys(GUIDANCE_LABELS);
  const groups = new Map(order.map((status) => [status, []]));
  for (const item of guidance ?? []) {
    if (!groups.has(item.guidance_status)) groups.set(item.guidance_status, []);
    groups.get(item.guidance_status).push(item);
  }
  return [...groups.entries()].filter(([, items]) => items.length > 0).map(([status, items]) => ({
    status, title: GUIDANCE_LABELS[status] ?? status,
    items: [...items].sort((a, b) => Number(Boolean(b.interest_match)) - Number(Boolean(a.interest_match))),
  }));
};

// ------------------------------------------------------------------ preparation plan
export const STANDING_TONE = {
  recommended: 'positive', eligible_not_ranked: 'positive', eligible_outside_interests: 'positive', conditions_apply: 'caution',
  availability_unconfirmed: 'caution', intake_requirements_under_review: 'caution', admissions_review: 'caution',
  more_information_needed: 'caution', requirements_not_established: 'neutral', other_routes: 'neutral',
  predictive_guidance: 'neutral', not_met: 'negative', not_offered: 'negative',
};

export const planLink = (programId) => `/preparation-plan?programId=${encodeURIComponent(programId)}`;

export const REQUIREMENTS_TONE = { confirmed: 'positive', provisional: 'caution', not_established: 'neutral' };
