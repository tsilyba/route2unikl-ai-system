// frontend/src/utils/adminProgrammes.js
//
// Helpers for the Admin "Manage Programmes" pages (Admin Batch 1): list filters, labels, client-side form checks
// and error descriptions. Plain JavaScript with no React or Firebase imports, so it can be tested with:
//   node --test src/utils/adminProgrammes.test.js
//
// The browser checks are a usability aid only. The backend (routes/admin_programs.py) validates every value again,
// requires the admin claim on every request and offers the write routes only with the local Firebase emulators.

export const PROGRAMMES_API_PATH = '/api/admin/programs';
export const MAX_SEARCH_LENGTH = 100;
export const MIN_REASON_LENGTH = 10;
export const MAX_REASON_LENGTH = 500;
export const MAX_RESOURCES = 30;
export const MAX_TEXT_LENGTH = 5000;
const PROGRAM_ID_PATTERN = /^[a-z0-9]+(?:_[a-z0-9]+)*$/;
const ISO_DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;

export const LEVEL_FILTERS = Object.freeze([
  Object.freeze({ value: 'Foundation', label: 'Foundation' }),
  Object.freeze({ value: 'Diploma', label: 'Diploma' }),
]);

export const PROGRAMME_STATUS_FILTERS = Object.freeze([
  Object.freeze({ value: 'active', label: 'Active' }),
  Object.freeze({ value: 'archived', label: 'Archived' }),
]);

const RULE_STATES = Object.freeze({
  RULES_VERIFIED: { label: 'Verified', tone: 'success' },
  RULES_PROVISIONAL: { label: 'Provisional', tone: 'info' },
  RULES_INCOMPLETE: { label: 'Incomplete', tone: 'warning' },
  RULES_CONFLICT: { label: 'Source conflict', tone: 'danger' },
  RULES_UNVERIFIED: { label: 'Unverified', tone: 'neutral', filterLabel: 'Unverified or no rules' },
  RULES_NO_SPM_PATHWAY: { label: 'No SPM pathway', tone: 'neutral' },
});

export const RULE_STATE_FILTERS = Object.freeze(
  Object.entries(RULE_STATES).map(([value, { label, filterLabel }]) => Object.freeze({ value, label: filterLabel ?? label })),
);

// Display only: `missing` (no rules object stored) is shown as "No rules yet", distinct from existing unverified rules.
export const getRuleStateLabel = (state, missing = false) =>
  (missing ? 'No rules yet' : RULE_STATES[state]?.label ?? 'Unknown');
export const getRuleStateTone = (state) => RULE_STATES[state]?.tone ?? 'neutral';

const RULE_STATE_HELP = {
  RULES_VERIFIED: 'Officially verified rules, confirmed for the listed intakes.',
  RULES_PROVISIONAL: 'Published rules used as a provisional baseline; not confirmed for 2027.',
  RULES_INCOMPLETE: 'Some requirements are unresolved; never produces a positive recommendation.',
  RULES_CONFLICT: 'Sources disagree; never produces a positive recommendation.',
  RULES_UNVERIFIED: 'The rules are not verified or not valid; they never produce a positive recommendation.',
  RULES_NO_SPM_PATHWAY: 'Only non-SPM routes are recorded.',
};
export const getRuleStateHelp = (state) => RULE_STATE_HELP[state] ?? '';

const OPERATION_LABELS = {
  update_details: 'Programme details edited',
  update_resources: 'Preparation resources edited',
  update_intakes: 'Application intakes edited',
  update_eligibility: 'Structured eligibility edited',
  archive: 'Programme archived',
  reactivate: 'Programme reactivated',
  create_draft: 'Programme draft created',
  update_draft: 'Programme draft edited',
  withdraw_draft: 'Programme draft withdrawn',
  publish_draft: 'Programme draft published',
  publish: 'Programme published from a draft',
};
export const getOperationLabel = (operation) => OPERATION_LABELS[operation] ?? 'Other change';

const valuesOf = (options) => new Set(options.map((option) => option.value));
const LEVEL_VALUES = valuesOf(LEVEL_FILTERS);
const STATUS_VALUES = valuesOf(PROGRAMME_STATUS_FILTERS);
const RULE_VALUES = valuesOf(RULE_STATE_FILTERS);
const INSTITUTE_PATTERN = /^[A-Z]{2,10}$/;

export const normaliseSearch = (value) =>
  typeof value === 'string' ? value.trim().replace(/\s+/g, ' ').slice(0, MAX_SEARCH_LENGTH) : '';

const pick = (value, allowed) => (allowed.has(value) ? value : '');
const pickInstitute = (value) => (INSTITUTE_PATTERN.test(value ?? '') ? value : '');

// Reads the list filters from the page URL; unknown values are ignored.
export const readProgrammeFilters = (searchParams) => {
  const get = (key) => searchParams.get(key) ?? '';
  return {
    search: normaliseSearch(get('search')),
    level: pick(get('level'), LEVEL_VALUES),
    status: pick(get('status'), STATUS_VALUES),
    institute: pickInstitute(get('institute')),
    ruleState: pick(get('rule_state'), RULE_VALUES),
  };
};

const filterEntries = ({ search, level, status, institute, ruleState }) => [
  ['search', normaliseSearch(search)],
  ['level', pick(level, LEVEL_VALUES)],
  ['status', pick(status, STATUS_VALUES)],
  ['institute', pickInstitute(institute)],
  ['rule_state', pick(ruleState, RULE_VALUES)],
];

// Used for both the page URL and the API query string (empty values omitted).
export const buildProgrammeSearchParams = (filters) => {
  const params = new URLSearchParams();
  for (const [key, value] of filterEntries(filters)) {
    if (value) params.set(key, value);
  }
  return params;
};

export const buildProgrammeListQuery = (filters) => {
  const query = buildProgrammeSearchParams(filters).toString();
  return query ? `?${query}` : '';
};

export const hasActiveProgrammeFilters = (filters) =>
  Boolean(filters.search || filters.level || filters.status || filters.institute || filters.ruleState);

export const isValidProgramId = (value) =>
  typeof value === 'string' && value.length > 0 && value.length <= 100 && PROGRAM_ID_PATTERN.test(value);

export const programmeDetailPath = (programId) => `/admin/programmes/${encodeURIComponent(programId)}`;

export const isHttpsLink = (value) =>
  typeof value === 'string' && value.startsWith('https://') && value.length > 8 && !/\s/.test(value);

// Collapses whitespace like the server does; returns an error message or null.
export const checkReason = (reason) => {
  const text = typeof reason === 'string' ? reason.trim().replace(/\s+/g, ' ') : '';
  if (text.length < MIN_REASON_LENGTH) return `Give a reason of at least ${MIN_REASON_LENGTH} characters.`;
  if (text.length > MAX_REASON_LENGTH) return `The reason can be at most ${MAX_REASON_LENGTH} characters.`;
  return null;
};

const checkText = (value, label, errors, maximum = MAX_TEXT_LENGTH) => {
  const text = typeof value === 'string' ? value.trim() : '';
  if (!text) errors.push(`${label} is required.`);
  else if (text.length > maximum) errors.push(`${label} can be at most ${maximum} characters.`);
};

export const checkDetails = ({ short_description, knowledge_context, campuses, link }) => {
  const errors = [];
  checkText(short_description, 'Short description', errors);
  checkText(knowledge_context, 'Knowledge context', errors);
  checkText(campuses, 'Campuses', errors);
  if (!isHttpsLink((link ?? '').trim())) errors.push('The programme link must be an https link without spaces.');
  return errors;
};

// Only the fields whose value differs from the stored programme (trimmed, like the server).
export const changedDetailFields = (program, form) => {
  const changed = {};
  for (const name of ['short_description', 'knowledge_context', 'campuses', 'link']) {
    const value = (form[name] ?? '').trim();
    if (value !== program[name]) changed[name] = value;
  }
  return changed;
};

export const EMPTY_RESOURCE = Object.freeze({ title: '', platform: '', subject: '', link: '' });

export const checkResources = (resources) => {
  const errors = [];
  if (!Array.isArray(resources)) return ['Resources must be a list.'];
  if (resources.length > MAX_RESOURCES) errors.push(`At most ${MAX_RESOURCES} resources are allowed.`);
  const links = new Set();
  resources.forEach((resource, index) => {
    const label = `Resource ${index + 1}`;
    for (const [name, title] of [['title', 'title'], ['platform', 'platform'], ['subject', 'subject']]) {
      checkText(resource?.[name], `${label} ${title}`, errors);
    }
    const link = (resource?.link ?? '').trim();
    if (!isHttpsLink(link)) errors.push(`${label} link must be an https link without spaces.`);
    else if (links.has(link)) errors.push(`${label} repeats a link that is already listed.`);
    links.add(link);
  });
  return errors;
};

export const trimResources = (resources) =>
  resources.map(({ title, platform, subject, link }) => ({
    title: title.trim(), platform: platform.trim(), subject: subject.trim(), link: link.trim(),
  }));

export const isIsoDate = (value) => {
  if (typeof value !== 'string' || !ISO_DATE_PATTERN.test(value)) return false;
  const date = new Date(`${value}T00:00:00Z`);
  return !Number.isNaN(date.getTime()) && date.toISOString().slice(0, 10) === value;
};

export const checkIntakes = ({ intakes, sourceDocument, sourceAsAt, active }, tokens) => {
  const errors = [];
  const unknown = intakes.filter((token) => !tokens.includes(token));
  if (unknown.length) errors.push(`Unknown intake: ${unknown.join(', ')}.`);
  if (active && intakes.length === 0) errors.push('An active programme needs at least one intake.');
  checkText(sourceDocument, 'Source document', errors, 500);
  if (!isIsoDate(sourceAsAt)) errors.push('The source date must be a valid date (YYYY-MM-DD).');
  return errors;
};

// Orders intake tokens as the approved convention does.
export const orderIntakes = (intakes, tokens) => tokens.filter((token) => intakes.includes(token));

export const parseEligibilityJson = (text) => {
  try {
    const value = JSON.parse(text);
    if (!value || typeof value !== 'object' || Array.isArray(value)) {
      return { value: null, error: 'The eligibility rules must be a JSON object.' };
    }
    return { value, error: null };
  } catch (error) {
    return { value: null, error: `This is not valid JSON: ${error.message}` };
  }
};

export const formatEligibilityJson = (eligibility) => JSON.stringify(eligibility ?? {}, null, 2);

// Subject IDs to readable names; unknown IDs (and the wildcard) are shown as such.
export const subjectName = (subjects, id) => {
  if (id === '*') return 'Any subject';
  return subjects?.find((subject) => subject.id === id)?.name ?? id;
};

// ------------------------------------------------------------------------------------------- errors
export class AdminProgrammesRequestError extends Error {
  constructor(status, code = null, reasons = []) {
    super(`Manage Programmes request failed (HTTP ${status})`);
    this.name = 'AdminProgrammesRequestError';
    this.status = status;
    this.code = code;
    this.reasons = Array.isArray(reasons) ? reasons : [];
  }
}

// FastAPI answers request-validation failures with a list; the service with {code, message, reasons}.
export const readErrorBody = (status, body) => {
  const detail = body?.detail;
  if (Array.isArray(detail)) {
    const reasons = detail
      .map((item) => {
        const where = Array.isArray(item?.loc) ? item.loc.filter((part) => part !== 'body').join('.') : '';
        return typeof item?.msg === 'string' ? `${where ? `${where}: ` : ''}${item.msg}` : null;
      })
      .filter(Boolean);
    return new AdminProgrammesRequestError(status, 'REQUEST_INVALID', reasons);
  }
  const reasons = Array.isArray(detail?.reasons) ? detail.reasons.filter((r) => typeof r === 'string') : [];
  return new AdminProgrammesRequestError(status, typeof detail?.code === 'string' ? detail.code : null, reasons);
};

// What to show when loading a page fails. Same sign-out behaviour as Manage Users.
export const describeProgrammeRequestError = (error) => {
  if (error?.name === 'ApiAuthError') {
    if (error.status === 401) {
      return { kind: 'session-expired', title: 'Session expired', message: 'Your session is no longer valid.',
        retry: false, signOut: true, autoSignOut: true };
    }
    if (error.status === 403) {
      return { kind: 'forbidden', title: 'Admin access not confirmed',
        message: 'The Route2UniKL server did not confirm administrator access for this account.', retry: false,
        signOut: true };
    }
    if (error.code === 'AUTH_SERVICE_UNAVAILABLE') {
      return { kind: 'auth-unavailable', title: 'Sign-in service temporarily unavailable',
        message: "We couldn't verify your sign-in right now. Please try again in a moment.", retry: true,
        signOut: false };
    }
  }
  if (error instanceof TypeError) {
    return { kind: 'server-unreachable', title: "Can't reach the Route2UniKL server",
      message: 'Check that the backend server is running, then try again.', retry: true, signOut: false };
  }
  if (error?.name === 'AdminProgrammesRequestError') {
    if (error.code === 'DRAFT_NOT_FOUND') {
      return { kind: 'not-found', title: 'Draft not found', message: 'No draft exists with this ID.',
        retry: false, signOut: false };
    }
    if (error.code === 'PROGRAM_NOT_FOUND' || error.status === 404) {
      return { kind: 'not-found', title: 'Programme not found', message: 'No programme exists with this ID.',
        retry: false, signOut: false };
    }
    if (error.code === 'PROGRAM_INVALID') {
      return { kind: 'invalid', title: 'Programme document is not valid',
        message: `This programme cannot be shown or changed here. ${error.reasons.join(' ')}`.trim(), retry: false,
        signOut: false };
    }
    if (error.status === 503) {
      return { kind: 'service-unavailable', title: 'Programme information unavailable',
        message: 'Firestore could not be reached. Please try again in a moment.', retry: true, signOut: false };
    }
    if (error.status === 422) {
      return { kind: 'invalid-request', title: 'Search or filter not accepted',
        message: 'Clear the search and filters, then try again.', retry: false, signOut: false };
    }
  }
  return { kind: 'error', title: 'Something went wrong',
    message: "We couldn't load programme information. Please try again.", retry: true, signOut: false };
};

// Feedback for a failed save. `reload` asks the page to offer reloading the programme.
export const describeWriteError = (error) => {
  if (error?.name === 'ApiAuthError') {
    return { tone: 'error', title: error.status === 401 ? 'Session expired' : 'Not allowed',
      message: error.message || 'Your sign-in could not be confirmed. Nothing was saved.', reasons: [], reload: false };
  }
  if (error instanceof TypeError) {
    return { tone: 'error', title: "Can't reach the Route2UniKL server",
      message: 'The change was not sent. Check that the backend is running, then try again.', reasons: [],
      reload: false };
  }
  const reasons = error?.reasons ?? [];
  switch (error?.code) {
    case 'PROGRAM_CHANGED':
      return { tone: 'warning', title: 'Programme changed meanwhile',
        message: 'Someone saved this programme after you opened it. Nothing was saved. Reload, then apply your change again.',
        reasons, reload: true };
    case 'NO_CHANGES':
      return { tone: 'info', title: 'Nothing to save', message: 'The values are the same as the stored ones.',
        reasons, reload: false };
    case 'VALIDATION_FAILED':
    case 'REQUEST_INVALID':
      return { tone: 'error', title: 'Some values are not valid', message: 'Nothing was saved.', reasons,
        reload: false };
    case 'OPERATION_BLOCKED':
      return { tone: 'warning', title: 'This change is not allowed', message: 'Nothing was saved.', reasons,
        reload: false };
    case 'WRITE_OUTCOME_UNKNOWN':
      return { tone: 'warning', title: 'Outcome unknown',
        message: 'The change may or may not have been saved. Reload the programme and check its change history before trying again.',
        reasons, reload: true };
    case 'PROGRAM_NOT_FOUND':
      return { tone: 'error', title: 'Programme not found', message: 'No programme exists with this ID.', reasons,
        reload: false };
    case 'DRAFT_EXISTS':
      return { tone: 'error', title: 'Draft already exists', message: 'A draft with this programme ID already exists. Nothing was saved.',
        reasons, reload: false };
    case 'PROGRAMME_CODE_IN_USE':
      return { tone: 'error', title: 'Programme code already in use',
        message: 'Another draft holds this programme code (possibly saved at the same moment). Nothing was saved.', reasons,
        reload: false };
    case 'DRAFT_NOT_FOUND':
      return { tone: 'error', title: 'Draft not found', message: 'No draft exists with this ID.', reasons, reload: false };
    case 'ANNOUNCEMENT_NOT_FOUND':
      return { tone: 'error', title: 'Announcement not found', message: 'No announcement exists with this ID.', reasons,
        reload: true };
    default:
      if (error?.status === 404) {
        return { tone: 'error', title: 'Editing is not available',
          message: 'Programme changes are only available when the backend runs with the local Firebase emulators.',
          reasons, reload: false };
      }
      return { tone: 'error', title: 'The change was not saved',
        message: 'Programme changes are temporarily unavailable. Please try again.', reasons, reload: false };
  }
};

export const formatDateTime = (iso) => {
  if (typeof iso !== 'string' || !iso) return '—';
  const date = new Date(iso);
  return Number.isNaN(date.getTime())
    ? '—'
    : date.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
};
