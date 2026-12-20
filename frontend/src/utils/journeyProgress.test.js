// frontend/src/utils/journeyProgress.test.js — node --test src/utils/journeyProgress.test.js
//
// M6-4 LOGIC-01: the reached journey step never decreases. Behaviour tests of the pure update rule and of the
// transaction wrapper against an in-memory store with Firestore's optimistic commit (a commit fails when the document
// changed after the transaction read it, and the transaction re-runs). The same wrapper runs against the real Firestore
// emulator and rules in firestore-tests (section 20).
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import {
  JOURNEY_STEP, JourneyProfileMissingError, journeyProgressUpdate, recordJourneyProgress, recordedStep,
} from './journeyProgress.js';

// ------------------------------------------------------------------ in-memory Firestore (optimistic transactions)
const memoryFirestore = (documents) => {
  const store = new Map(Object.entries(documents).map(([path, data]) => [path, { data: structuredClone(data), version: 1 }]));
  const stats = { attempts: 0, commits: 0 };
  const db = { store, stats, beforeCommit: null };
  const doc = (database, collection, id) => ({ database, path: `${collection}/${id}` });
  const runTransaction = async (database, body) => {
    for (let attempt = 0; attempt < 5; attempt += 1) {
      stats.attempts += 1;
      const reads = new Map();
      const writes = [];
      const transaction = {
        get: async (ref) => {
          const entry = store.get(ref.path);
          reads.set(ref.path, entry?.version ?? 0);
          return { exists: () => Boolean(entry), data: () => structuredClone(entry?.data) };
        },
        update: (ref, fields) => { writes.push([ref.path, fields]); },
      };
      const result = await body(transaction);
      if (database.beforeCommit) await database.beforeCommit();
      if ([...reads].every(([path, version]) => (store.get(path)?.version ?? 0) === version)) {
        for (const [path, fields] of writes) {
          const entry = store.get(path);
          entry.data = { ...entry.data, ...fields };
          entry.version += 1;
        }
        if (writes.length) stats.commits += 1;
        return result;
      }
    }
    throw new Error('transaction failed after 5 attempts');
  };
  return { db, firestore: { db, doc, runTransaction } };
};

const directWrite = (db, path, fields) => {        // another tab's committed write
  const entry = db.store.get(path);
  entry.data = { ...entry.data, ...fields };
  entry.version += 1;
};

const PROFILE = {
  name: 'Fictional Student', email: 'fictional@example.test', role: 'spm_leaver', createdAt: '2026-11-01',
  chosenInterests: ['Computing'], hasCompletedProfile: true, hasUploadedResults: true,
};
const setup = (fields, others = {}) => memoryFirestore({ 'users/s1': { ...PROFILE, ...fields }, ...others });
const stored = (db, uid = 's1') => db.store.get(`users/${uid}`).data;

const viewRecommendations = (firestore, uid = 's1') =>
  recordJourneyProgress(firestore, uid, JOURNEY_STEP.RECOMMENDATIONS_VIEWED, { hasViewedRecommendations: true });
const openPlan = (firestore, uid = 's1') => recordJourneyProgress(firestore, uid, JOURNEY_STEP.PREPARATION_PLAN_OPENED);

// ------------------------------------------------------------------ the update rule
describe('journeyProgressUpdate (pure)', () => {
  test('raises the step, never lowers it, and names only the changed fields', () => {
    assert.deepEqual(journeyProgressUpdate({ currentStep: 5 }, 4, { hasViewedRecommendations: true }),
      { hasViewedRecommendations: true });
    assert.deepEqual(journeyProgressUpdate({ currentStep: 5, hasViewedRecommendations: true }, 4,
      { hasViewedRecommendations: true }), {}, 'a repeated visit writes nothing');
    assert.deepEqual(journeyProgressUpdate({ currentStep: 4 }, 5), { currentStep: 5 });
    assert.deepEqual(journeyProgressUpdate({ currentStep: 3 }, 4, { hasViewedRecommendations: true }),
      { hasViewedRecommendations: true, currentStep: 4 });
    assert.deepEqual(journeyProgressUpdate({ currentStep: 5 }, 5), {});
  });

  test('missing or malformed stored steps are "not recorded" and receive the page step', () => {
    for (const value of [undefined, null, 0, 6, 9, -1, 2.5, '5', true, [], {}]) {
      const profile = value === undefined ? {} : { currentStep: value };
      assert.deepEqual(journeyProgressUpdate(profile, 3), { currentStep: 3 }, JSON.stringify(value));
    }
    assert.deepEqual(journeyProgressUpdate(null, 2), { currentStep: 2 });
    assert.deepEqual([1, 2, 3, 4, 5].map(recordedStep), [1, 2, 3, 4, 5]);
  });

  test('lists and dates are always written as page data; primitives only when they change', () => {
    const when = new Date('2026-12-21T00:00:00Z');
    assert.deepEqual(journeyProgressUpdate({ currentStep: 5, chosenInterests: ['A'], hasCompletedProfile: true }, 2,
      { chosenInterests: ['A'], hasCompletedProfile: true, updatedAt: when }), { chosenInterests: ['A'], updatedAt: when });
  });

  test('invalid arguments are refused before anything is written', () => {
    for (const step of [0, 6, 4.5, '4', null, undefined]) {
      assert.throws(() => journeyProgressUpdate({}, step), RangeError, String(step));
    }
    assert.throws(() => journeyProgressUpdate({}, 4, { currentStep: 4 }), TypeError);
    assert.throws(() => journeyProgressUpdate({}, 4, null), TypeError);
  });
});

// ------------------------------------------------------------------ the transaction wrapper
describe('recordJourneyProgress (transaction behaviour)', () => {
  test('1. step 5 -> revisit Recommendations -> remains 5', async () => {
    const { db, firestore } = setup({ currentStep: 5, hasViewedRecommendations: true });
    assert.deepEqual(await viewRecommendations(firestore), {});
    assert.equal(stored(db).currentStep, 5);
    assert.equal(db.stats.commits, 0, 'nothing written');
  });

  test('2. step 4 -> open Preparation Plan -> becomes 5', async () => {
    const { db, firestore } = setup({ currentStep: 4, hasViewedRecommendations: true });
    assert.deepEqual(await openPlan(firestore), { currentStep: 5 });
    assert.equal(stored(db).currentStep, 5);
  });

  test('3. step 3 -> view Recommendations -> becomes 4', async () => {
    const { db, firestore } = setup({ currentStep: 3 });
    await viewRecommendations(firestore);
    assert.equal(stored(db).currentStep, 4);
    assert.equal(stored(db).hasViewedRecommendations, true);
  });

  test('4. repeated visits and refreshes of every page never regress progress', async () => {
    const { db, firestore } = setup({ currentStep: 2 });
    const visits = [3, 4, 5, 4, 3, 2, 4, 5, 5, 4, 2];
    for (const step of visits) {
      await recordJourneyProgress(firestore, 's1', step, step === 4 ? { hasViewedRecommendations: true } : {});
      assert.ok(stored(db).currentStep >= Math.min(5, step));
    }
    assert.equal(stored(db).currentStep, 5);
  });

  test('5. a stale tab (page loaded at step 3) cannot overwrite newer progress', async () => {
    const { db, firestore } = setup({ currentStep: 3 });
    directWrite(db, 'users/s1', { currentStep: 5 });        // another tab reached the plan after this page loaded
    await viewRecommendations(firestore);
    assert.equal(stored(db).currentStep, 5);
  });

  test('6. a write committed between the transaction read and its commit makes it re-run on the newer value', async () => {
    const { db, firestore } = setup({ currentStep: 3 });
    let interleaved = false;
    db.beforeCommit = async () => {
      if (interleaved) return;
      interleaved = true;
      directWrite(db, 'users/s1', { currentStep: 5 });       // the other tab commits step 5 in between
    };
    assert.deepEqual(await viewRecommendations(firestore), { hasViewedRecommendations: true });
    assert.equal(db.stats.attempts, 2, 'the first attempt was rejected and re-run');
    assert.equal(stored(db).currentStep, 5);
    assert.equal(stored(db).hasViewedRecommendations, true);
  });

  test('6b. concurrent writers from several tabs end at the highest step', async () => {
    const { db, firestore } = setup({ currentStep: 2 });
    await Promise.all([3, 5, 4, 2, 4, 3].map((step) => recordJourneyProgress(firestore, 's1', step)));
    assert.equal(stored(db).currentStep, 5);
  });

  test('7. a malformed stored step is replaced by the page step; a missing profile is never created', async () => {
    const { db, firestore } = setup({ currentStep: '5' });
    await openPlan(firestore);
    assert.equal(stored(db).currentStep, 5);
    const empty = memoryFirestore({});
    await assert.rejects(openPlan(empty.firestore, 'ghost'), JourneyProfileMissingError);
    assert.equal(empty.db.store.size, 0);
  });

  test('8. other profile fields and 10. the legacy completion flag remain unchanged', async () => {
    for (const legacy of [true, false, undefined]) {
      const fields = { currentStep: 3, ...(legacy === undefined ? {} : { hasCompletedPreparationPlan: legacy }) };
      const { db, firestore } = setup(fields);
      const before = structuredClone(stored(db));
      await viewRecommendations(firestore);
      await openPlan(firestore);
      await viewRecommendations(firestore);
      await recordJourneyProgress(firestore, 's1', JOURNEY_STEP.ASSESSMENT_COMPLETED);
      assert.deepEqual(stored(db), { ...before, currentStep: 5, hasViewedRecommendations: true }, String(legacy));
      assert.equal(Object.hasOwn(stored(db), 'hasCompletedPreparationPlan'), legacy !== undefined);
    }
  });

  test('9. progress is written only to the named student', async () => {
    const { db, firestore } = setup({ currentStep: 3 }, { 'users/s2': { ...PROFILE, currentStep: 2 } });
    const other = structuredClone(stored(db, 's2'));
    await openPlan(firestore, 's1');
    assert.deepEqual(stored(db, 's2'), other);
  });
});
