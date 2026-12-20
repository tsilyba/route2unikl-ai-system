// frontend/src/utils/journeyProgress.js
//
// Student journey progress (M6-4 LOGIC-01). users/{uid}.currentStep is the HIGHEST journey step the student has reached:
//   1 Registered · 2 Interests chosen · 3 Assessment completed · 4 Recommendations viewed · 5 Preparation plan opened
// (admin labels: utils/adminUsers.js; the dashboard counts step 5 as "Opened preparation plan"). Revisiting an earlier
// page, retaking the assessment or choosing interests again never lowers it; no journey reset workflow exists.
//
// A valid stored step is an integer from 1 to 5 (firestore.rules; the admin dashboard counts anything else as "Not
// recorded"). A missing or malformed stored value is treated as not recorded, so the page's step is written.
//
// Concurrency: the read and the write happen in ONE Firestore transaction. The step is compared with the value read
// inside the transaction (never with a page-load snapshot), and Firestore commits the update only if the document is
// unchanged since that read; otherwise the transaction re-runs on the newer value. A stale tab or a simultaneous write
// therefore cannot replace a higher step with a lower one.
//
// No Firebase import: the caller passes { db, doc, runTransaction } from 'firebase/firestore', so the same code runs in
// the app, in the Node unit tests and against the Firestore emulator (firestore-tests). The update names only the
// fields it changes; the document is never rewritten, and fields not named (including the legacy
// preparation-plan flag, LOGIC-02) are never touched.

export const JOURNEY_STEP = Object.freeze({
  REGISTERED: 1,
  INTERESTS_CHOSEN: 2,
  ASSESSMENT_COMPLETED: 3,
  RECOMMENDATIONS_VIEWED: 4,
  PREPARATION_PLAN_OPENED: 5,
});

// The stored step if it is valid, otherwise null ("not recorded").
export const recordedStep = (value) => (Number.isInteger(value) && value >= 1 && value <= 5 ? value : null);

const isPlainValue = (value) => value === null || typeof value !== 'object';

// The fields to write for reaching `step` (with the page's own `fields`), given the stored profile. Pure function.
// currentStep is included only when it raises a valid stored step (or replaces a missing or malformed one). A field in
// `fields` with a primitive value already stored is left out, so a repeated visit writes nothing; lists and dates (for
// example chosenInterests, updatedAt) are always written, as the page's own data.
export const journeyProgressUpdate = (stored, step, fields = {}) => {
  if (recordedStep(step) === null) throw new RangeError('A journey step is an integer from 1 to 5.');
  if (!fields || typeof fields !== 'object' || Object.hasOwn(fields, 'currentStep')) {
    throw new TypeError('Pass the journey step as `step`, not in `fields`.');
  }
  const current = stored && typeof stored === 'object' ? stored : {};
  const update = {};
  for (const [name, value] of Object.entries(fields)) {
    if (isPlainValue(value) && Object.hasOwn(current, name) && current[name] === value) continue;
    update[name] = value;
  }
  const reached = recordedStep(current.currentStep);
  if (reached === null || reached < step) update.currentStep = step;
  return update;
};

export class JourneyProfileMissingError extends Error {
  constructor() {
    super('The student profile does not exist.');
    this.name = 'JourneyProfileMissingError';
    this.code = 'PROFILE_NOT_FOUND';
  }
}

// Records that the signed-in student reached `step` (and saves `fields`) in one transaction on users/{uid}. Resolves to
// the fields written ({} when nothing changed). Never creates the profile (registration does): a missing profile
// rejects with JourneyProfileMissingError, as the previous updateDoc did.
export const recordJourneyProgress = async ({ db, doc, runTransaction }, uid, step, fields = {}) => {
  journeyProgressUpdate({}, step, fields);                       // validate the arguments before any Firestore call
  const ref = doc(db, 'users', uid);
  return runTransaction(db, async (transaction) => {
    const snapshot = await transaction.get(ref);
    if (!snapshot.exists()) throw new JourneyProfileMissingError();
    const update = journeyProgressUpdate(snapshot.data(), step, fields);
    if (Object.keys(update).length > 0) transaction.update(ref, update);
    return update;
  });
};
