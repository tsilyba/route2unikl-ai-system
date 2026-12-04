// frontend/src/utils/adminLabels.js
//
// Administrator-friendly display labels (Admin UI refinement). Display only: stored values (intake tokens, statuses,
// grades, links) are never changed. Plain JavaScript, testable with:
//   node --test src/utils/adminLabels.test.js

const MONTHS = {
  JAN: 'January', FEB: 'February', MAR: 'March', APR: 'April', MAY: 'May', JUN: 'June', JUL: 'July', AUG: 'August',
  SEP: 'September', OCT: 'October', NOV: 'November', DEC: 'December',
};

// "2027-JAN-FEB" -> "January/February 2027"; unknown tokens are shown unchanged.
export const formatIntake = (token) => {
  const match = /^(\d{4})-([A-Z]{3})(?:-([A-Z]{3}))?$/.exec(token ?? '');
  if (!match || !MONTHS[match[2]] || (match[3] && !MONTHS[match[3]])) return token ?? '';
  const months = match[3] ? `${MONTHS[match[2]]}/${MONTHS[match[3]]}` : MONTHS[match[2]];
  return `${months} ${match[1]}`;
};

export const formatIntakes = (tokens, empty = 'None recorded') =>
  Array.isArray(tokens) && tokens.length ? tokens.map(formatIntake).join(', ') : empty;

// "source_conflict" / "owner_supplied" / "PROVISIONAL" -> "Source conflict" / "Owner supplied" / "Provisional".
export const humanise = (value) => {
  if (typeof value !== 'string' || !value) return '—';
  const text = value.replace(/[_-]+/g, ' ').trim().toLowerCase();
  return text.charAt(0).toUpperCase() + text.slice(1);
};

// Minimum-grade wording used by UniKL requirements: C is a credit, E a pass.
export const gradeRequirement = (grade) => {
  if (grade === 'C') return 'Credit (C or above)';
  if (grade === 'E') return 'Pass (E or above)';
  if (grade === 'NONE' || !grade) return 'No minimum';
  return `Grade ${grade} or above`;
};

const FEATURE_STATES = {
  available: { label: 'Available', tone: 'success' },
  not_active: { label: 'Not active yet', tone: 'neutral' },
  restricted: { label: 'Restricted', tone: 'warning' },
  unavailable: { label: 'Unavailable', tone: 'neutral' },
  read_only: { label: 'Read-only', tone: 'neutral' },
};
export const featureState = (state) => FEATURE_STATES[state] ?? { label: humanise(state), tone: 'neutral' };

// A readable name for a link: the site name without "www." (the destination itself is unchanged).
export const linkLabel = (url) => {
  try {
    return new URL(url).hostname.replace(/^www\./, '');
  } catch {
    return 'link';
  }
};

const BACKEND_MODES = { emulator: 'Local development (Firebase emulators)', production: 'Live system', staging: 'Staging',
  not_configured: 'Not configured' };
export const backendModeLabel = (mode) => BACKEND_MODES[mode] ?? humanise(mode);

// Suggests a programme ID in the catalogue's style (unikl_<institute>_<level>_<words>); the server still checks it.
export const suggestProgrammeId = ({ institute, level, title }) => {
  const stop = new Set(['in', 'of', 'and', 'the', 'for', 'diploma', 'foundation', 'bachelor']);
  const words = (title ?? '').toLowerCase().normalize('NFKD').replace(/[^a-z0-9\s]/g, ' ').split(/\s+/)
    .filter((word) => word && !stop.has(word)).slice(0, 4);
  const parts = ['unikl', (institute ?? '').toLowerCase(), (level ?? '').toLowerCase(), ...words]
    .map((part) => part.replace(/[^a-z0-9]/g, '')).filter(Boolean);
  return parts.join('_').slice(0, 100).replace(/_+$/, '');
};
