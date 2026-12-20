// firestore-tests/account-access.suite.mjs
//
// Route2UniKL - Firestore Security Rules tests for the PRODUCTION rules file ../firestore.rules (the file
// firebase.json deploys). M5-2 adopted the account-access guard (designed and tested in M3B-1B-P0 / M3C as the
// test-only account-access.experimental.rules, now retired) and removed browser writes to ai_assessments (F-2).
//
// Runs, against ../firestore.rules:
//   - the original regression tests (sections 1-12, shared-rules-suite.mjs), with an active account_access record
//     for every identity; the owner's profile delete (F-3) and browser ai_assessments writes (F-2) are DENIED;
//   - the account-access guard tests (sections 0 and 13-16: active, disabled, deleting, deleted, missing and
//     malformed records; re-enabled accounts and session thresholds; backend-only account_access; ownership,
//     Admin claim and queries);
//   - no browser deletion of student documents (section 17, M3C / F-3);
//   - no browser assessment writes (section 18, M5-2 / F-2);
//   - journey progress never decreases through the app's transactional writer (section 20, M6-4 LOGIC-01);
//   - the Profile page writes only the student's changed name, never a stale document (section 21, M6-4 DATA-01);
//   - the rules never let a browser lower a recorded journey step (section 22, M6-4);
//   - the journey writer's bounded race recovery under those rules (section 23, M6-4).
//
// Loaded by rules.test.mjs (npm test). Runs ONLY against the local Firestore emulator under a demo- project.

import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import { assertFails, assertSucceeds } from '@firebase/rules-unit-testing';
import {
  Timestamp,
  collection,
  collectionGroup,
  deleteDoc,
  deleteField,
  doc,
  documentId,
  getDoc,
  getDocs,
  query,
  runTransaction,
  setDoc,
  updateDoc,
  where,
} from 'firebase/firestore';
import {
  JOURNEY_STEP,
  JourneyProfileMissingError,
  recordJourneyProgress,
} from '../frontend/src/utils/journeyProgress.js';
import { saveProfileEdits } from '../frontend/src/utils/profileEdit.js';
import {
  ADMIN,
  LEGACY,
  NEW_STUDENT,
  STUDENT_A,
  STUDENT_B,
  adminDb,
  anonDb,
  assessmentPayload,
  dbAs,
  defineRegressionTests,
  manualResultsPayload,
  registrationPayload,
  setupRulesEnvironment,
  stringClaimAdminDb,
  testEnv,
} from './shared-rules-suite.mjs';

// ------------------------------------ account-access guard fixtures (M3B-1B-P0)
// Every identity used in this file starts with an active, well-formed
// account_access record. Without it, the original tests that expect success
// would fail, and the original deny tests would pass for the wrong reason (the
// guard, not the ownership or payload check they are meant to exercise).
// Guard tests overwrite or remove the record where they need another state.
const ACTIVE_RECORD = { state: 'active', version: 1 };
const FIXTURE_UIDS = [
  STUDENT_A.uid, STUDENT_B.uid, NEW_STUDENT.uid, LEGACY.uid, ADMIN.uid,
  'admin2', 'oldStudent', 'noEmailUser', 'anonUser',
];

// Reference second for session-threshold tests: 2027-01-15T08:00:00Z.
const S = 1_800_000_000;

const RULES_SOURCE = setupRulesEnvironment({
  rulesFile: new URL('../firestore.rules', import.meta.url),
  seed: (db) => Promise.all(FIXTURE_UIDS.map((uid) => setDoc(doc(db, 'account_access', uid), ACTIVE_RECORD))),
});
if (!RULES_SOURCE.includes('function isActiveOwner(uid)')) {
  throw new Error('Refusing to run: the loaded rules file does not contain the account-access guard.');
}

// Backend-side helpers (security rules bypassed), standing in for the Admin SDK.
const setAccessRecord = (uid, record) =>
  testEnv.withSecurityRulesDisabled((context) =>
    setDoc(doc(context.firestore(), 'account_access', uid), record));
const removeAccessRecord = (uid) =>
  testEnv.withSecurityRulesDisabled((context) =>
    deleteDoc(doc(context.firestore(), 'account_access', uid)));
const removePrivateDocuments = (uid) =>
  testEnv.withSecurityRulesDisabled((context) =>
    Promise.all(['users', 'results', 'ai_assessments'].map((name) =>
      deleteDoc(doc(context.firestore(), name, uid)))));

// What the backend sees for one uid (null = document absent).
const backendView = async (uid) => {
  const view = {};
  await testEnv.withSecurityRulesDisabled(async (context) => {
    for (const name of ['account_access', 'users', 'results', 'ai_assessments']) {
      const snap = await getDoc(doc(context.firestore(), name, uid));
      view[name] = snap.exists() ? snap.data() : null;
    }
  });
  return view;
};

// Applies assertSucceeds or assertFails to each labelled operation in turn and
// names the operation in any failure.
const expectEach = async (expectation, operations, context) => {
  for (const [label, operation] of operations) {
    try {
      await expectation(operation());
    } catch (error) {
      throw new Error(`${context} / ${label}: ${error.message}`);
    }
  }
};

// Every operation the rules permit on an owner's EXISTING private documents
// (STUDENT_B owns all three). Since M3C no browser delete is permitted (see
// ownerDeleteOps and section 17).
const existingDocumentOps = (db, owner) => [
  ['get users', () => getDoc(doc(db, 'users', owner.uid))],
  ['get results', () => getDoc(doc(db, 'results', owner.uid))],
  ['get ai_assessments', () => getDoc(doc(db, 'ai_assessments', owner.uid))],
  ['update users', () => updateDoc(doc(db, 'users', owner.uid), { currentStep: 3, updatedAt: new Date() })],
  // Student Batch 1: no browser write to results; M5-2 (F-2): none to ai_assessments (the backend is the only writer).
];

// Browser deletes of an owner's private documents: denied in every state (M3C).
const ownerDeleteOps = (db, owner) => ['users', 'results', 'ai_assessments'].map((name) =>
  [`delete ${name}`, () => deleteDoc(doc(db, name, owner.uid))]);

// Every create the rules permit (NEW_STUDENT owns no documents yet).
const createOps = (db, owner) => [
  ['create users', () => setDoc(doc(db, 'users', owner.uid), registrationPayload(owner))],
];

// =============================================================================
describe('0. Rules inventory: every allow on a private collection is guarded (M3B-1B-P0)', () => {
  // Matching allow statements are combined with OR, so a single unguarded allow
  // on a path would bypass the guard. This lists every allow statement in the
  // rules file with its enclosing match and requires the exact reviewed list.
  const EXPECTED_ALLOWS = [
    ['/users/{uid}', 'get', 'isActiveOwner(uid)'],
    ['/users/{uid}', 'create', 'isActiveOwner(uid) && isValidNewUser()'],
    ['/users/{uid}', 'update', 'isActiveOwner(uid) && isValidUserUpdate()'],
    // M3C: no '/users/{uid}' delete. Deletion is the protected backend workflow only.
    ['/results/{uid}', 'get', 'isActiveOwner(uid)'],
    // Student Batch 1: no browser create/update of results (FastAPI writes with the Admin SDK).
    ['/ai_assessments/{uid}', 'get', 'isActiveOwner(uid)'],
    // M5-2 (F-2): no '/ai_assessments/{uid}' create or update. Written by the backend only.
    ['/account_access/{uid}', 'read,write', 'false'],
    ['/programs/{programId}', 'read', 'true'],
    ['/programs/{programId}', 'write', 'false'],
    ['/{document=**}', 'read,write', 'false'],
  ];
  const PRIVATE_PATHS = ['/users/{uid}', '/results/{uid}', '/ai_assessments/{uid}'];

  it('the allow statements are exactly the reviewed list, and every private-collection allow starts with the guard', () => {
    const code = RULES_SOURCE.replace(/\/\/.*$/gm, '');
    const allows = [];
    let enclosingMatch = null;
    for (const line of code.split('\n')) {
      const match = line.match(/^\s*match\s+(\S+)\s*\{/);
      if (match) enclosingMatch = match[1];
      const allow = line.match(/^\s*allow\s+([a-z,\s]+?)\s*:\s*if\s+(.+?);\s*$/);
      if (allow) allows.push([enclosingMatch, allow[1].replace(/\s+/g, ''), allow[2]]);
    }
    assert.equal((code.match(/\ballow\b/g) ?? []).length, allows.length, 'every allow statement is on one line and was parsed');
    assert.deepEqual(allows, EXPECTED_ALLOWS);
    const privateAllows = allows.filter(([path]) => PRIVATE_PATHS.includes(path));
    assert.equal(privateAllows.length, 5);   // M5-2 (F-2): ai_assessments has get only (5 = users get/create/update, results get, ai_assessments get)
    for (const [path, methods, condition] of privateAllows) {
      assert.match(condition, /^isActiveOwner\(uid\)( && |$)/, `${path} ${methods}`);
      assert.doesNotMatch(methods, /delete|write/, `${path}: no browser delete of student documents (M3C)`);
    }
  });
});

// Sections 1-12: the original 44 regression tests, run against ../firestore.rules (the owner's profile delete and
// browser ai_assessments writes are denied, so the tests that depend on them assert the denial).
defineRegressionTests({ ownerCanDeleteProfile: false, browserAssessmentWrites: false });

// =============================================================================
describe('13. Account-access guard: only an active, well-formed record grants access (M3B-1B-P0)', () => {
  it('control: with an active record every permitted operation succeeds', async () => {
    await expectEach(assertSucceeds, existingDocumentOps(dbAs(STUDENT_B), STUDENT_B), 'active STUDENT_B');
    await expectEach(assertSucceeds, createOps(dbAs(NEW_STUDENT), NEW_STUDENT), 'active NEW_STUDENT');
  });

  for (const state of ['disabled', 'deleting', 'deleted']) {
    it(`${state} account: every read, update and delete of own documents is denied; data unchanged`, async () => {
      await setAccessRecord(STUDENT_B.uid, { state, version: 2 });
      const before = await backendView(STUDENT_B.uid);
      await expectEach(assertFails, existingDocumentOps(dbAs(STUDENT_B), STUDENT_B), state);
      assert.deepEqual(await backendView(STUDENT_B.uid), before);
    });

    it(`${state} account: cannot create own documents`, async () => {
      await setAccessRecord(NEW_STUDENT.uid, { state, version: 2 });
      await expectEach(assertFails, createOps(dbAs(NEW_STUDENT), NEW_STUDENT), state);
      const view = await backendView(NEW_STUDENT.uid);
      assert.deepEqual([view.users, view.results, view.ai_assessments], [null, null, null]);
    });
  }

  it('deletion: documents removed by the backend cannot be recreated or read by a still-valid session', async () => {
    const db = dbAs(STUDENT_B); // session that started before the deletion
    for (const state of ['deleting', 'deleted']) {
      await setAccessRecord(STUDENT_B.uid, { state, version: 3 });
      await removePrivateDocuments(STUDENT_B.uid); // backend clean-up step
      await expectEach(assertFails, createOps(db, STUDENT_B), state);
      await expectEach(assertFails, [
        ['get users', () => getDoc(doc(db, 'users', STUDENT_B.uid))],
        ['get results', () => getDoc(doc(db, 'results', STUDENT_B.uid))],
      ], state);
      const view = await backendView(STUDENT_B.uid);
      assert.deepEqual([view.users, view.results, view.ai_assessments], [null, null, null], state);
    }
  });

  it('missing record: every operation is denied (fail closed)', async () => {
    await removeAccessRecord(STUDENT_B.uid);
    await removeAccessRecord(NEW_STUDENT.uid);
    await expectEach(assertFails, existingDocumentOps(dbAs(STUDENT_B), STUDENT_B), 'missing record');
    await expectEach(assertFails, createOps(dbAs(NEW_STUDENT), NEW_STUDENT), 'missing record');
  });

  describe('malformed record: every operation is denied, even for a session newer than any threshold', () => {
    const MALFORMED_RECORDS = [
      ['empty document', {}],
      ['state missing', { version: 1 }],
      ['version missing', { state: 'active' }],
      ['state is not a string', { state: true, version: 1 }],
      ['state is an unknown value', { state: 'enabled', version: 1 }],
      ['state has the wrong case', { state: 'Active', version: 1 }],
      ['state has trailing whitespace', { state: 'active ', version: 1 }],
      ['version is a string', { state: 'active', version: '1' }],
      ['version is a float', { state: 'active', version: 1.5 }],
      ['version is negative', { state: 'active', version: -1 }],
      ['sessionsValidAfter is null', { state: 'active', version: 1, sessionsValidAfter: null }],
      ['sessionsValidAfter is a string', { state: 'active', version: 1, sessionsValidAfter: '2027-01-15T08:00:00Z' }],
      ['sessionsValidAfter is a number (milliseconds)', { state: 'active', version: 1, sessionsValidAfter: S * 1000 }],
      ['sessionsValidAfter is a map', { state: 'active', version: 1, sessionsValidAfter: { seconds: S, nanoseconds: 0 } }],
      ['misspelt threshold field (sessionValidAfter)', { state: 'active', version: 1, sessionValidAfter: new Timestamp(S, 0) }],
      ['unexpected extra field', { state: 'active', version: 1, admin: true }],
    ];
    const freshSession = { auth_time: S + 3600 };

    for (const [label, record] of MALFORMED_RECORDS) {
      it(label, async () => {
        await setAccessRecord(STUDENT_B.uid, record);
        await setAccessRecord(NEW_STUDENT.uid, record);
        await expectEach(assertFails, existingDocumentOps(dbAs(STUDENT_B, freshSession), STUDENT_B), label);
        await expectEach(assertFails, createOps(dbAs(NEW_STUDENT, freshSession), NEW_STUDENT), label);
      });
    }
  });
});

// =============================================================================
describe('14. Re-enabled accounts: the session must start after sessionsValidAfter (M3B-1B-P0)', () => {
  // auth_time is in whole seconds. The rule accepts only auth_time > ceil(threshold).
  const reenabled = (threshold) => ({ state: 'active', version: 4, sessionsValidAfter: threshold });
  const session = (authTime) => ({ auth_time: authTime });
  const readAndWrite = (db) => [
    ['get users', () => getDoc(doc(db, 'users', STUDENT_B.uid))],
    // results and ai_assessments are backend-written (Student Batch 1, M5-2), so a profile update is the browser
    // write under test.
    ['update users', () => updateDoc(doc(db, 'users', STUDENT_B.uid), { currentStep: 3, updatedAt: new Date() })],
  ];

  // [threshold label, threshold, auth_time, allowed, reason]
  const BOUNDARY_CASES = [
    ['S+0.25s', new Timestamp(S, 250_000_000), S - 3600, false, 'old session'],
    ['S+0.25s', new Timestamp(S, 250_000_000), S - 1, false, 'one second before'],
    ['S+0.25s', new Timestamp(S, 250_000_000), S, false, 'same second; the sign-in may precede the threshold'],
    ['S+0.25s', new Timestamp(S, 250_000_000), S + 1, false, 'ceil(threshold); rejected as a safety margin'],
    ['S+0.25s', new Timestamp(S, 250_000_000), S + 2, true, 'first accepted second'],
    ['S+0.25s', new Timestamp(S, 250_000_000), S + 3600, true, 'new session'],
    ['S exactly', new Timestamp(S, 0), S - 1, false, 'one second before'],
    ['S exactly', new Timestamp(S, 0), S, false, 'same second; a rounded auth_time may be up to 0.5 s early'],
    ['S exactly', new Timestamp(S, 0), S + 1, true, 'first accepted second'],
    ['S+1us', new Timestamp(S, 1_000), S, false, 'a floor(toMillis / 1000) comparison would accept this'],
    ['S+1us', new Timestamp(S, 1_000), S + 1, false, 'ceil(threshold)'],
    ['S+1us', new Timestamp(S, 1_000), S + 2, true, 'first accepted second'],
    ['S+0.999999s', new Timestamp(S, 999_999_000), S + 1, false, 'ceil(threshold)'],
    ['S+0.999999s', new Timestamp(S, 999_999_000), S + 2, true, 'first accepted second'],
  ];

  for (const [thresholdLabel, threshold, authTime, allowed, reason] of BOUNDARY_CASES) {
    const offset = authTime - S;
    const authLabel = `S${offset < 0 ? '' : '+'}${offset}`;
    it(`threshold ${thresholdLabel}, auth_time ${authLabel}: ${allowed ? 'allowed' : 'denied'} (${reason})`, async () => {
      await setAccessRecord(STUDENT_B.uid, reenabled(threshold));
      const expectation = allowed ? assertSucceeds : assertFails;
      await expectEach(expectation, readAndWrite(dbAs(STUDENT_B, session(authTime))), `auth_time ${authLabel}`);
    });
  }

  it('an old session is denied every operation; a new session is allowed every operation', async () => {
    const threshold = new Timestamp(S, 250_000_000);
    await setAccessRecord(STUDENT_B.uid, reenabled(threshold));
    await setAccessRecord(NEW_STUDENT.uid, reenabled(threshold));
    await expectEach(assertFails, existingDocumentOps(dbAs(STUDENT_B, session(S - 60)), STUDENT_B), 'old session');
    await expectEach(assertFails, createOps(dbAs(NEW_STUDENT, session(S - 60)), NEW_STUDENT), 'old session');
    await expectEach(assertSucceeds, existingDocumentOps(dbAs(STUDENT_B, session(S + 60)), STUDENT_B), 'new session');
    await expectEach(assertSucceeds, createOps(dbAs(NEW_STUDENT, session(S + 60)), NEW_STUDENT), 'new session');
  });

  const INVALID_AUTH_TIMES = [
    ['missing', undefined],
    ['null', null],
    ['a numeric string', String(S + 3600)],
    ['a float', S + 3600.5],
    ['a boolean', true],
  ];

  it('a missing or non-integer auth_time is denied when a threshold exists', async () => {
    await setAccessRecord(STUDENT_B.uid, reenabled(new Timestamp(S, 0)));
    for (const [label, authTime] of INVALID_AUTH_TIMES) {
      await expectEach(assertFails, readAndWrite(dbAs(STUDENT_B, { auth_time: authTime })), `auth_time ${label}`);
    }
  });

  it('control: without a threshold auth_time is not consulted (only re-enabled accounts depend on it)', async () => {
    for (const [label, authTime] of INVALID_AUTH_TIMES) {
      await expectEach(assertSucceeds, readAndWrite(dbAs(STUDENT_B, { auth_time: authTime })), `auth_time ${label}`);
    }
  });

  it('a threshold never overrides a non-active state', async () => {
    for (const state of ['disabled', 'deleting', 'deleted']) {
      await setAccessRecord(STUDENT_B.uid, { state, version: 5, sessionsValidAfter: new Timestamp(S, 0) });
      await expectEach(assertFails, existingDocumentOps(dbAs(STUDENT_B, session(S + 3600)), STUDENT_B), state);
    }
  });
});

// =============================================================================
describe('15. account_access is backend-only: no browser reads or writes (M3B-1B-P0)', () => {
  const recordOps = (db, uid, { exists = true } = {}) => [
    ['get', () => getDoc(doc(db, 'account_access', uid))],
    ['list', () => getDocs(collection(db, 'account_access'))],
    ['query by document ID', () => getDocs(query(collection(db, 'account_access'), where(documentId(), '==', uid)))],
    ['collection-group query', () => getDocs(collectionGroup(db, 'account_access'))],
    ['create or overwrite as active', () => setDoc(doc(db, 'account_access', uid), { state: 'active', version: 99 })],
    ...(exists
      ? [
        ['update state to active', () => updateDoc(doc(db, 'account_access', uid), { state: 'active' })],
        ['remove the session threshold', () => updateDoc(doc(db, 'account_access', uid), { sessionsValidAfter: deleteField() })],
        ['move the session threshold back', () => updateDoc(doc(db, 'account_access', uid), { sessionsValidAfter: new Timestamp(0, 0) })],
        ['delete', () => deleteDoc(doc(db, 'account_access', uid))],
      ]
      : []),
    ['write a sub-collection document', () => setDoc(doc(db, 'account_access', uid, 'notes', 'x'), { any: 'value' })],
  ];

  const CALLERS = [
    ['active student, own record', () => dbAs(STUDENT_A), STUDENT_A.uid],
    ['active student, another student\'s record', () => dbAs(STUDENT_A), STUDENT_B.uid],
    ['Admin (admin: true), own record', adminDb, ADMIN.uid],
    ['Admin (admin: true), a student\'s record', adminDb, STUDENT_B.uid],
    ['admin: "true" string claim, a student\'s record', stringClaimAdminDb, STUDENT_B.uid],
    ['signed-out visitor', anonDb, STUDENT_B.uid],
  ];

  for (const [label, makeDb, uid] of CALLERS) {
    it(`${label}: every read and write is denied; record unchanged`, async () => {
      await expectEach(assertFails, recordOps(makeDb(), uid), label);
      assert.deepEqual((await backendView(uid)).account_access, ACTIVE_RECORD);
    });
  }

  it('a disabled student cannot re-activate their own record', async () => {
    const record = { state: 'disabled', version: 2 };
    await setAccessRecord(STUDENT_B.uid, record);
    await expectEach(assertFails, recordOps(dbAs(STUDENT_B), STUDENT_B.uid), 'disabled student');
    assert.deepEqual((await backendView(STUDENT_B.uid)).account_access, record);
    await assertFails(getDoc(doc(dbAs(STUDENT_B), 'users', STUDENT_B.uid)));
  });

  it('a student without a record cannot create one for themselves', async () => {
    await removeAccessRecord(NEW_STUDENT.uid);
    await expectEach(assertFails, recordOps(dbAs(NEW_STUDENT), NEW_STUDENT.uid, { exists: false }), 'no record');
    assert.equal((await backendView(NEW_STUDENT.uid)).account_access, null);
  });

  it('a re-enabled student with an old session cannot remove or move their session threshold', async () => {
    const record = { state: 'active', version: 4, sessionsValidAfter: new Timestamp(S, 0) };
    await setAccessRecord(STUDENT_B.uid, record);
    await expectEach(assertFails, recordOps(dbAs(STUDENT_B, { auth_time: S - 60 }), STUDENT_B.uid), 'old session');
    assert.deepEqual((await backendView(STUDENT_B.uid)).account_access, record);
  });
});

// =============================================================================
describe('16. The guard never widens access: ownership, Admin claim and queries (M3B-1B-P0)', () => {
  it('an active student cannot read, write or create another student\'s documents', async () => {
    const db = dbAs(STUDENT_A);
    await expectEach(assertFails, existingDocumentOps(db, STUDENT_B), 'STUDENT_A on STUDENT_B');
    await expectEach(assertFails, createOps(db, NEW_STUDENT), 'STUDENT_A on NEW_STUDENT');
  });

  it('an Admin with an active record still cannot access students\' documents from the browser', async () => {
    for (const [label, makeDb] of [['admin: true', adminDb], ['admin: "true"', stringClaimAdminDb]]) {
      await expectEach(assertFails, existingDocumentOps(makeDb(), STUDENT_B), label);
      await expectEach(assertFails, createOps(makeDb(), NEW_STUDENT), label);
    }
  });

  it('collection and collection-group queries stay denied for an active owner, even filtered to self', async () => {
    const db = dbAs(STUDENT_B);
    await expectEach(assertFails, [
      ['list users', () => getDocs(collection(db, 'users'))],
      ['query users by own document ID', () => getDocs(query(collection(db, 'users'), where(documentId(), '==', STUDENT_B.uid)))],
      ['query results by own userId', () => getDocs(query(collection(db, 'results'), where('userId', '==', STUDENT_B.uid)))],
      ['query ai_assessments by own userId', () => getDocs(query(collection(db, 'ai_assessments'), where('userId', '==', STUDENT_B.uid)))],
      ['collection group users', () => getDocs(collectionGroup(db, 'users'))],
      ['collection group results', () => getDocs(collectionGroup(db, 'results'))],
      ['collection group ai_assessments', () => getDocs(collectionGroup(db, 'ai_assessments'))],
    ], 'active STUDENT_B');
  });
});

// =============================================================================
describe('17. No browser deletion of student documents (M3C)', () => {
  // Account deletion is the protected backend workflow (Admin SDK: rules bypassed). A browser deletion left
  // results / ai_assessments behind (S4) and let a student re-create their profile with another student type
  // (S5/W1).
  it('an active owner cannot delete any of their own documents; data unchanged', async () => {
    const before = await backendView(STUDENT_B.uid);
    await expectEach(assertFails, ownerDeleteOps(dbAs(STUDENT_B), STUDENT_B), 'active STUDENT_B');
    assert.deepEqual(await backendView(STUDENT_B.uid), before);
  });

  it('a re-enabled owner with a fresh session still cannot delete their documents', async () => {
    await setAccessRecord(STUDENT_B.uid, { state: 'active', version: 4, sessionsValidAfter: new Timestamp(S, 0) });
    const fresh = dbAs(STUDENT_B, { auth_time: S + 3600 });
    await expectEach(assertSucceeds, existingDocumentOps(fresh, STUDENT_B), 'control: fresh session is allowed');
    await expectEach(assertFails, ownerDeleteOps(fresh, STUDENT_B), 'fresh session');
  });

  it('owners in any other state, other students, Admin and visitors cannot delete them either', async () => {
    const callers = [
      ['STUDENT_A on STUDENT_B', () => dbAs(STUDENT_A)],
      ['Admin (admin: true)', adminDb],
      ['admin: "true" string claim', stringClaimAdminDb],
      ['signed-out visitor', anonDb],
    ];
    for (const [label, makeDb] of callers) {
      await expectEach(assertFails, ownerDeleteOps(makeDb(), STUDENT_B), label);
    }
    for (const state of ['disabled', 'deleting', 'deleted']) {
      await setAccessRecord(STUDENT_B.uid, { state, version: 2 });
      await expectEach(assertFails, ownerDeleteOps(dbAs(STUDENT_B, { auth_time: S + 3600 }), STUDENT_B), state);
    }
    const view = await backendView(STUDENT_B.uid);
    assert.ok(view.users && view.results && view.ai_assessments, 'every document still exists');
  });

  it('the backend deletion (rules bypassed) still removes all three documents, and they cannot be re-created', async () => {
    const session = dbAs(STUDENT_B); // a session from before the deletion
    await setAccessRecord(STUDENT_B.uid, { state: 'deleting', version: 2 });
    await removePrivateDocuments(STUDENT_B.uid);
    await setAccessRecord(STUDENT_B.uid, { state: 'deleted', version: 4 });
    await expectEach(assertFails, createOps(session, STUDENT_B), 'deleted');
    const view = await backendView(STUDENT_B.uid);
    assert.deepEqual([view.users, view.results, view.ai_assessments], [null, null, null]);
    assert.deepEqual(view.account_access, { state: 'deleted', version: 4 });
  });
});

// =============================================================================
describe('18. No browser assessment writes (M5-2, finding F-2)', () => {
  // Negative controls for F-2: each operation below was allowed by the pre-M5-2 rules for an active owner with a
  // valid payload (isValidAssessment). The backend (Admin SDK) is now the only writer of ai_assessments.
  const writes = (db, owner) => [
    ['create own ai_assessments', () => setDoc(doc(db, 'ai_assessments', owner.uid), assessmentPayload(owner))],
    ['update own ai_assessments', () => updateDoc(doc(db, 'ai_assessments', owner.uid), { isDemoMode: false })],
    ['overwrite own ai_assessments', () => setDoc(doc(db, 'ai_assessments', owner.uid),
      assessmentPayload(owner, { isDemoMode: false }))],
  ];

  it('an active owner with a valid payload cannot create, update or overwrite their assessment record', async () => {
    await expectEach(assertFails, writes(dbAs(NEW_STUDENT), NEW_STUDENT), 'active NEW_STUDENT (no record yet)');
    await expectEach(assertFails, writes(dbAs(STUDENT_B), STUDENT_B), 'active STUDENT_B (backend record exists)');
    const view = await backendView(NEW_STUDENT.uid);
    assert.equal(view.ai_assessments, null, 'nothing was created');
  });

  it('another student, an Admin-claim client and a signed-out client cannot write it either', async () => {
    for (const [label, makeDb] of [['STUDENT_A', () => dbAs(STUDENT_A)], ['admin claim', adminDb],
      ['string admin claim', stringClaimAdminDb], ['signed out', anonDb]]) {
      await expectEach(assertFails, writes(makeDb(), STUDENT_B), label);
    }
  });

  it('the owner can still read the backend-written record while the account is active', async () => {
    await assertSucceeds(getDoc(doc(dbAs(STUDENT_B), 'ai_assessments', STUDENT_B.uid)));
    await setAccessRecord(STUDENT_B.uid, { state: 'disabled', version: 2 });
    await assertFails(getDoc(doc(dbAs(STUDENT_B), 'ai_assessments', STUDENT_B.uid)));
  });
});

// =============================================================================
describe('19. Legacy and archived student records are backend-only (M6-2)', () => {
  // M6-1 found pre-Batch-2 assessment_sessions under auto IDs with a `uid` field and an obsolete spm_results
  // collection; M6-2 adds legacy_archive/{uid} (verbatim copies of replaced legacy records). No rule allows any of
  // them: the catch-all denies every browser read, write and query, for the owner, other students, an Admin-claim
  // client and a signed-out client. Only the backend (Admin SDK) reads or writes them.
  const AUTO_ID = 'AutoIdLegacySession001';
  const seedLegacy = () => testEnv.withSecurityRulesDisabled((context) => Promise.all([
    setDoc(doc(context.firestore(), 'assessment_sessions', AUTO_ID), { uid: STUDENT_B.uid, status: 'in_progress' }),
    setDoc(doc(context.firestore(), 'assessment_sessions', STUDENT_B.uid),
      { schemaVersion: 1, uid: STUDENT_B.uid, status: 'submitted' }),
    setDoc(doc(context.firestore(), 'spm_results', STUDENT_B.uid), { userId: STUDENT_B.uid, status: 'verified' }),
    setDoc(doc(context.firestore(), 'legacy_archive', STUDENT_B.uid),
      { schemaVersion: 1, uid: STUDENT_B.uid, records: [{ kind: 'results', data: { status: 'verified' } }] }),
  ]));
  const ops = (db) => [
    ['get own legacy session (auto ID)', () => getDoc(doc(db, 'assessment_sessions', AUTO_ID))],
    ['get own current session', () => getDoc(doc(db, 'assessment_sessions', STUDENT_B.uid))],
    ['query sessions by uid', () => getDocs(query(collection(db, 'assessment_sessions'), where('uid', '==', STUDENT_B.uid)))],
    ['get own spm_results', () => getDoc(doc(db, 'spm_results', STUDENT_B.uid))],
    ['get own legacy_archive', () => getDoc(doc(db, 'legacy_archive', STUDENT_B.uid))],
    ['list legacy_archive', () => getDocs(collection(db, 'legacy_archive'))],
    ['collection-group legacy_archive', () => getDocs(collectionGroup(db, 'legacy_archive'))],
    ['write own legacy_archive', () => setDoc(doc(db, 'legacy_archive', STUDENT_B.uid), { schemaVersion: 1, records: [] })],
    ['delete own legacy_archive', () => deleteDoc(doc(db, 'legacy_archive', STUDENT_B.uid))],
    ['rewrite own legacy session', () => updateDoc(doc(db, 'assessment_sessions', AUTO_ID), { status: 'submitted' })],
    ['create own spm_results', () => setDoc(doc(db, 'spm_results', NEW_STUDENT.uid), { status: 'verified' })],
    ['delete own spm_results', () => deleteDoc(doc(db, 'spm_results', STUDENT_B.uid))],
  ];

  it('the active owner can neither read nor write them', async () => {
    await seedLegacy();
    await expectEach(assertFails, ops(dbAs(STUDENT_B)), 'active STUDENT_B (owner)');
    await assertSucceeds(getDoc(doc(dbAs(STUDENT_B), 'users', STUDENT_B.uid)));    // control: the guard is open
  });

  it('nor can another student, an Admin-claim client or a signed-out client', async () => {
    await seedLegacy();
    for (const [label, makeDb] of [['STUDENT_A', () => dbAs(STUDENT_A)], ['admin claim', adminDb],
      ['string admin claim', stringClaimAdminDb], ['signed out', anonDb]]) {
      await expectEach(assertFails, ops(makeDb()), label);
    }
    let view = null;
    await testEnv.withSecurityRulesDisabled(async (context) => {
      view = (await getDoc(doc(context.firestore(), 'legacy_archive', STUDENT_B.uid))).data();
    });
    assert.equal(view.records.length, 1, 'nothing was changed');
  });
});

// ------------------------------------------------------------------------------------------------------------------
// 20. M6-4 LOGIC-01: the reached journey step never decreases. The app's own writer (frontend/src/utils/journeyProgress.js,
// the code the pages run) with the real web SDK transaction against these rules. The rules themselves still accept a
// lower step (sections 1-12: "revisiting the profile step"); monotonic progress is the writer's guarantee, enforced
// atomically by the transaction (read and conditional update commit only if the document is unchanged since the read).
describe('20. Journey progress never decreases through the transactional writer (M6-4 LOGIC-01)', () => {
  const firestoreOf = (db, run = runTransaction) => ({ db, doc, runTransaction: run });
  const progress = (db, uid, step, fields) => recordJourneyProgress(firestoreOf(db), uid, step, fields);
  const viewRecommendations = (db, uid = STUDENT_A.uid) =>
    progress(db, uid, JOURNEY_STEP.RECOMMENDATIONS_VIEWED, { hasViewedRecommendations: true });
  const openPlan = (db, uid = STUDENT_A.uid) => progress(db, uid, JOURNEY_STEP.PREPARATION_PLAN_OPENED);
  const seedProfile = (uid, fields) => testEnv.withSecurityRulesDisabled((context) =>
    updateDoc(doc(context.firestore(), 'users', uid), fields));
  const profileOf = async (uid) => (await backendView(uid)).users;

  it('step 5 -> revisit Recommendations -> remains 5 (nothing written)', async () => {
    await seedProfile(STUDENT_A.uid, { currentStep: 5, hasViewedRecommendations: true });
    const before = await profileOf(STUDENT_A.uid);
    assert.deepEqual(await assertSucceeds(viewRecommendations(dbAs(STUDENT_A))), {});
    assert.deepEqual(await profileOf(STUDENT_A.uid), before);
  });

  it('step 4 -> open the Preparation Plan -> 5; step 3 -> view Recommendations -> 4', async () => {
    await seedProfile(STUDENT_A.uid, { currentStep: 4 });
    await assertSucceeds(openPlan(dbAs(STUDENT_A)));
    assert.equal((await profileOf(STUDENT_A.uid)).currentStep, 5);
    await seedProfile(STUDENT_A.uid, { currentStep: 3 });
    await assertSucceeds(viewRecommendations(dbAs(STUDENT_A)));
    const after = await profileOf(STUDENT_A.uid);
    assert.equal(after.currentStep, 4);
    assert.equal(after.hasViewedRecommendations, true);
  });

  it('repeated visits, refreshes, a retake and new interests never lower the step', async () => {
    const tab = dbAs(STUDENT_A);
    await openPlan(tab);
    for (const visit of [() => viewRecommendations(tab), () => openPlan(tab), () => viewRecommendations(tab),
      () => progress(tab, STUDENT_A.uid, JOURNEY_STEP.ASSESSMENT_COMPLETED),
      () => progress(tab, STUDENT_A.uid, JOURNEY_STEP.INTERESTS_CHOSEN,
        { chosenInterests: ['Engineering Technology'], hasCompletedProfile: true, updatedAt: new Date() })]) {
      await assertSucceeds(visit());
      assert.equal((await profileOf(STUDENT_A.uid)).currentStep, 5);
    }
    assert.deepEqual((await profileOf(STUDENT_A.uid)).chosenInterests, ['Engineering Technology'], 'interests still saved');
  });

  it('a stale tab cannot overwrite newer progress from another tab', async () => {
    const staleTab = dbAs(STUDENT_A);                       // loaded while the student was at step 2
    assert.equal((await getDoc(doc(staleTab, 'users', STUDENT_A.uid))).data().currentStep, 2);
    await assertSucceeds(openPlan(dbAs(STUDENT_A)));        // the other tab reaches step 5
    await assertSucceeds(progress(staleTab, STUDENT_A.uid, JOURNEY_STEP.ASSESSMENT_COMPLETED));
    assert.equal((await profileOf(STUDENT_A.uid)).currentStep, 5);
  });

  it('a commit by another tab between the transaction read and its commit: the newer step is kept, the page field saved', async () => {
    await seedProfile(STUDENT_A.uid, { currentStep: 3 });
    const slowTab = dbAs(STUDENT_A);
    const otherTab = dbAs(STUDENT_A);
    let runs = 0;                                            // runTransaction calls (application level)
    let attempts = 0;                                        // callback runs (SDK retries included)
    let paused = false;
    const interleaving = (db, body) => (runs += 1) && runTransaction(db, async (transaction) => {
      attempts += 1;
      return body({
        get: async (ref) => {
          const snapshot = await transaction.get(ref);
          if (!paused) {
            paused = true;                                   // the other tab commits step 5 after this read
            await updateDoc(doc(otherTab, 'users', STUDENT_A.uid), { currentStep: 5 });
          }
          return snapshot;
        },
        update: (ref, fields) => transaction.update(ref, fields),
      });
    });
    const written = await assertSucceeds(recordJourneyProgress(firestoreOf(slowTab, interleaving), STUDENT_A.uid,
      JOURNEY_STEP.RECOMMENDATIONS_VIEWED, { hasViewedRecommendations: true }));
    // Under the hardened rules (section 22) the first commit (step 4 over the stored 5) is DENIED, not a conflict, so
    // the SDK does not re-run it; the helper's single bounded recovery transaction re-reads 5 and saves the flag only.
    assert.deepEqual([runs, attempts], [2, 2], 'one denied transaction + one recovery transaction');
    assert.deepEqual(written, { hasViewedRecommendations: true });
    const after = await profileOf(STUDENT_A.uid);
    assert.equal(after.currentStep, 5);
    assert.equal(after.hasViewedRecommendations, true);
  });

  it('simultaneous writers in several tabs end at the highest step', async () => {
    const tabs = [dbAs(STUDENT_A), dbAs(STUDENT_A), dbAs(STUDENT_A)];
    await Promise.all([
      progress(tabs[0], STUDENT_A.uid, JOURNEY_STEP.ASSESSMENT_COMPLETED),
      openPlan(tabs[1]),
      viewRecommendations(tabs[2]),
    ]);
    const after = await profileOf(STUDENT_A.uid);
    assert.equal(after.currentStep, 5);
    assert.equal(after.hasViewedRecommendations, true);
  });

  it('missing or malformed stored steps are "not recorded" and receive the page step; no profile is created', async () => {
    await assertSucceeds(progress(dbAs(STUDENT_B), STUDENT_B.uid, JOURNEY_STEP.ASSESSMENT_COMPLETED));  // no currentStep
    assert.equal((await profileOf(STUDENT_B.uid)).currentStep, 3);
    for (const [malformed, step, expected] of [['5', 5, 5], [9, 4, 4], [true, 3, 3]]) {
      await seedProfile(STUDENT_A.uid, { currentStep: malformed });
      await assertSucceeds(progress(dbAs(STUDENT_A), STUDENT_A.uid, step));
      assert.equal((await profileOf(STUDENT_A.uid)).currentStep, expected, JSON.stringify(malformed));
    }
    await assert.rejects(openPlan(dbAs(NEW_STUDENT), NEW_STUDENT.uid), JourneyProfileMissingError);
    assert.equal((await profileOf(NEW_STUDENT.uid)), null, 'the writer never creates a profile');
  });

  it('other profile fields and the legacy completion flag (LOGIC-02) are left unchanged', async () => {
    for (const legacy of [true, false]) {
      await seedProfile(STUDENT_A.uid, { currentStep: 3, hasCompletedPreparationPlan: legacy });
      const before = await profileOf(STUDENT_A.uid);
      const tab = dbAs(STUDENT_A);
      await viewRecommendations(tab);
      await openPlan(tab);
      await viewRecommendations(tab);
      assert.deepEqual(await profileOf(STUDENT_A.uid),
        { ...before, currentStep: 5, hasViewedRecommendations: true }, `legacy flag ${legacy}`);
    }
  });

  it('progress cannot be written to another student, and the rules still apply to the writer', async () => {
    const otherBefore = await profileOf(STUDENT_B.uid);
    await assertFails(openPlan(dbAs(STUDENT_A), STUDENT_B.uid));
    await assertFails(openPlan(adminDb(), STUDENT_B.uid));
    await assertFails(openPlan(anonDb(), STUDENT_B.uid));
    assert.deepEqual(await profileOf(STUDENT_B.uid), otherBefore);
    await setAccessRecord(STUDENT_A.uid, { state: 'disabled', version: 2 });
    const ownBefore = await profileOf(STUDENT_A.uid);
    await assertFails(openPlan(dbAs(STUDENT_A)));
    assert.deepEqual(await profileOf(STUDENT_A.uid), ownBefore, 'a disabled account changes nothing');
  });
});

// ------------------------------------------------------------------------------------------------------------------
// 21. M6-4 DATA-01: the Profile page (frontend/src/utils/profileEdit.js, the code Profile.jsx runs) writes only the
// student's changed `name`, never the document it loaded. The rules still accept a whole-document write of allowed
// fields (last test), so the protection is the page's field-scoped save; journey progress keeps its transactional
// writer (section 20).
describe('21. The Profile save writes only the changed name, never a stale document (M6-4 DATA-01)', () => {
  const saving = (db) => ({ db, doc, updateDoc });
  const journey = (db) => ({ db, doc, runTransaction });
  const profileOf = async (uid) => (await backendView(uid)).users;
  const seedProfile = (uid, fields) => testEnv.withSecurityRulesDisabled((context) =>
    updateDoc(doc(context.firestore(), 'users', uid), fields));
  const openProfile = async (db, uid = STUDENT_A.uid) => (await getDoc(doc(db, 'users', uid))).data();
  const LEGACY_FIELDS = { hasUploadedResults: true, hasCompletedPreparationPlan: false, legacyNote: 'older app field' };

  it('a profile tab opened at step 2 saves a name edit after another tab reached step 5: only the name changes', async () => {
    await seedProfile(STUDENT_A.uid, LEGACY_FIELDS);
    const profileTab = dbAs(STUDENT_A);
    const loaded = await openProfile(profileTab);
    assert.equal(loaded.currentStep, 2);
    const otherTab = dbAs(STUDENT_A);                       // the student continues the journey elsewhere
    for (const [step, fields] of [[JOURNEY_STEP.ASSESSMENT_COMPLETED, {}],
      [JOURNEY_STEP.RECOMMENDATIONS_VIEWED, { hasViewedRecommendations: true }], [JOURNEY_STEP.PREPARATION_PLAN_OPENED, {}]]) {
      await assertSucceeds(recordJourneyProgress(journey(otherTab), STUDENT_A.uid, step, fields));
    }
    const advanced = await profileOf(STUDENT_A.uid);
    assert.deepEqual(await assertSucceeds(saveProfileEdits(saving(profileTab), STUDENT_A.uid, loaded,
      { ...loaded, name: 'Edited Name' })), { name: 'Edited Name' });
    const after = await profileOf(STUDENT_A.uid);
    assert.deepEqual(after, { ...advanced, name: 'Edited Name' }, 'only the name changed');
    assert.equal(after.currentStep, 5);
    assert.equal(after.hasViewedRecommendations, true);
    assert.equal(after.hasCompletedPreparationPlan, false, 'legacy flag unchanged (LOGIC-02)');
    assert.deepEqual(after.chosenInterests, ['Computing & Digital Technology']);
    assert.equal(after.hasUploadedResults, true);
    assert.equal(after.legacyNote, 'older app field');
  });

  it('saving an unchanged profile writes nothing, so newer data (progress or a name saved elsewhere) survives', async () => {
    const profileTab = dbAs(STUDENT_A);
    const loaded = await openProfile(profileTab);
    await assertSucceeds(recordJourneyProgress(journey(dbAs(STUDENT_A)), STUDENT_A.uid, JOURNEY_STEP.PREPARATION_PLAN_OPENED));
    const otherTab = dbAs(STUDENT_A);
    await assertSucceeds(saveProfileEdits(saving(otherTab), STUDENT_A.uid, await openProfile(otherTab),
      { name: 'Saved Elsewhere' }));
    const before = await profileOf(STUDENT_A.uid);
    assert.deepEqual(await assertSucceeds(saveProfileEdits(saving(profileTab), STUDENT_A.uid, loaded, { ...loaded })), {});
    assert.deepEqual(await profileOf(STUDENT_A.uid), before);
  });

  it('two tabs editing the name: the last saved name wins, and nothing else changes', async () => {
    const [tab1, tab2] = [dbAs(STUDENT_A), dbAs(STUDENT_A)];
    const [loaded1, loaded2] = [await openProfile(tab1), await openProfile(tab2)];
    await saveProfileEdits(saving(tab1), STUDENT_A.uid, loaded1, { ...loaded1, name: 'First' });
    await saveProfileEdits(saving(tab2), STUDENT_A.uid, loaded2, { ...loaded2, name: 'Second' });
    const after = await profileOf(STUDENT_A.uid);
    assert.deepEqual(after, { ...loaded1, name: 'Second' });
  });

  it('a missing profile is never created by the Profile save', async () => {
    const db = dbAs(NEW_STUDENT);
    const empty = { name: '', email: '', role: '' };         // the page defaults when no profile exists
    assert.deepEqual(await saveProfileEdits(saving(db), NEW_STUDENT.uid, empty, { ...empty }), {});
    await assert.rejects(saveProfileEdits(saving(db), NEW_STUDENT.uid, empty, { ...empty, name: 'Typed' }),
      (error) => error.code === 'not-found' || error.code === 'permission-denied');
    assert.equal(await profileOf(NEW_STUDENT.uid), null);
  });

  it('another student\'s profile cannot be changed, and the rules and account guard still apply', async () => {
    const otherBefore = await profileOf(STUDENT_B.uid);
    const loaded = { name: 'x' };
    await assertFails(saveProfileEdits(saving(dbAs(STUDENT_A)), STUDENT_B.uid, loaded, { name: 'Hijack' }));
    await assertFails(saveProfileEdits(saving(adminDb()), STUDENT_B.uid, loaded, { name: 'Hijack' }));
    await assertFails(saveProfileEdits(saving(anonDb()), STUDENT_B.uid, loaded, { name: 'Hijack' }));
    assert.deepEqual(await profileOf(STUDENT_B.uid), otherBefore);
    const own = await openProfile(dbAs(STUDENT_A));
    await assertFails(saveProfileEdits(saving(dbAs(STUDENT_A)), STUDENT_A.uid, own, { name: '' }));
    await assertFails(saveProfileEdits(saving(dbAs(STUDENT_A)), STUDENT_A.uid, own, { name: 'x'.repeat(101) }));
    await setAccessRecord(STUDENT_A.uid, { state: 'disabled', version: 2 });
    await assertFails(saveProfileEdits(saving(dbAs(STUDENT_A)), STUDENT_A.uid, own, { name: 'Disabled Edit' }));
    assert.deepEqual(await profileOf(STUDENT_A.uid), own, 'nothing changed');
  });

  it('after a Profile save, LOGIC-01 and LOGIC-02 hold: revisits keep step 5, the legacy flag is untouched', async () => {
    await seedProfile(STUDENT_A.uid, { currentStep: 5, hasCompletedPreparationPlan: true });
    const tab = dbAs(STUDENT_A);
    const loaded = await openProfile(tab);
    await saveProfileEdits(saving(tab), STUDENT_A.uid, loaded, { ...loaded, name: 'After Save' });
    await recordJourneyProgress(journey(tab), STUDENT_A.uid, JOURNEY_STEP.RECOMMENDATIONS_VIEWED,
      { hasViewedRecommendations: true });
    await recordJourneyProgress(journey(tab), STUDENT_A.uid, JOURNEY_STEP.PREPARATION_PLAN_OPENED);
    const after = await profileOf(STUDENT_A.uid);
    assert.equal(after.currentStep, 5);
    assert.equal(after.hasCompletedPreparationPlan, true);
    assert.equal(after.name, 'After Save');
  });

  it('an old whole-document save: the rules deny lowering the step (M6-4), but other stale fields remain a limitation', async () => {
    const staleTab = dbAs(STUDENT_A);
    const stale = await openProfile(staleTab);               // step 2, no recommendations viewed yet
    await recordJourneyProgress(journey(dbAs(STUDENT_A)), STUDENT_A.uid, JOURNEY_STEP.RECOMMENDATIONS_VIEWED,
      { hasViewedRecommendations: true });
    await recordJourneyProgress(journey(dbAs(STUDENT_A)), STUDENT_A.uid, JOURNEY_STEP.PREPARATION_PLAN_OPENED);
    const advanced = await profileOf(STUDENT_A.uid);
    await assertFails(updateDoc(doc(staleTab, 'users', STUDENT_A.uid), { ...stale, name: 'Old Client' }));
    assert.deepEqual(await profileOf(STUDENT_A.uid), advanced, 'a pre-DATA-01 client can no longer lower the step');
    // Limitation: without a step change, a stale copy of the other allowed fields is still accepted by the rules.
    const { currentStep, ...staleWithoutStep } = stale;
    assert.equal(currentStep, 2);
    await assertSucceeds(updateDoc(doc(staleTab, 'users', STUDENT_A.uid),
      { ...staleWithoutStep, hasViewedRecommendations: false, name: 'Old Client' }));
    const after = await profileOf(STUDENT_A.uid);
    assert.equal(after.currentStep, 5);
    assert.equal(after.hasViewedRecommendations, false, 'progress flags are not protected by the rules');
  });
});

// ------------------------------------------------------------------------------------------------------------------
// 22. M6-4 rule hardening: a recorded users.currentStep (integer 1-5) can never be lowered by a browser client, whatever
// the payload; equal or higher valid steps, and every update that does not change the step, work as before. A missing
// or malformed stored value is "not recorded" and may be replaced by any valid step (the app and the admin dashboard
// treat it the same way). Direct SDK writes (not the app's helper), so the rules alone are tested.
describe('22. Rules: a recorded journey step never decreases (M6-4)', () => {
  const ref = (user = STUDENT_A, owner = user) => doc(dbAs(user), 'users', owner.uid);
  const seedProfile = (uid, fields) => testEnv.withSecurityRulesDisabled((context) =>
    updateDoc(doc(context.firestore(), 'users', uid), fields));
  const removeStep = (uid) => seedProfile(uid, { currentStep: deleteField() });
  const stepOf = async (uid) => (await backendView(uid)).users.currentStep;

  it('every stored step 1-5 accepts an equal or higher step and denies a lower one', async () => {
    for (let stored = 1; stored <= 5; stored += 1) {
      for (let next = 1; next <= 5; next += 1) {
        await seedProfile(STUDENT_A.uid, { currentStep: stored });
        const write = updateDoc(ref(), { currentStep: next });
        if (next >= stored) await assertSucceeds(write);
        else await assertFails(write);
        assert.equal(await stepOf(STUDENT_A.uid), next >= stored ? next : stored, `${stored} -> ${next}`);
      }
    }
  });

  it('5 -> 4 (revisiting Recommendations) and 5 -> 2 (choosing interests again) are denied with the old payloads', async () => {
    await seedProfile(STUDENT_A.uid, { currentStep: 5, hasViewedRecommendations: true, hasCompletedPreparationPlan: true });
    await assertFails(updateDoc(ref(), { currentStep: 4, hasViewedRecommendations: true }));
    await assertFails(updateDoc(ref(), { chosenInterests: ['Engineering Technology'], currentStep: 2,
      hasCompletedProfile: true, updatedAt: new Date() }));
    await assertFails(updateDoc(ref(), { currentStep: 3 }));
    const after = (await backendView(STUDENT_A.uid)).users;
    assert.equal(after.currentStep, 5);
    assert.deepEqual(after.chosenInterests, ['Computing & Digital Technology'], 'a denied write changes nothing');
  });

  it('4 -> 5 (opening the plan) and 3 -> 4 (viewing Recommendations) are allowed; the legacy flag is untouched', async () => {
    await seedProfile(STUDENT_A.uid, { currentStep: 4, hasCompletedPreparationPlan: false });
    await assertSucceeds(updateDoc(ref(), { currentStep: 5 }));
    await seedProfile(STUDENT_A.uid, { currentStep: 3 });
    await assertSucceeds(updateDoc(ref(), { currentStep: 4, hasViewedRecommendations: true }));
    const after = (await backendView(STUDENT_A.uid)).users;
    assert.equal(after.currentStep, 4);
    assert.equal(after.hasCompletedPreparationPlan, false);
  });

  it('updates that do not change the step work at every step: name, interests, flags, same-step payloads', async () => {
    await seedProfile(STUDENT_A.uid, { currentStep: 5 });
    await assertSucceeds(updateDoc(ref(), { name: 'Renamed Student' }));
    await assertSucceeds(updateDoc(ref(), { chosenInterests: ['Engineering Technology'], hasCompletedProfile: true,
      updatedAt: new Date() }));
    await assertSucceeds(updateDoc(ref(), { hasUploadedResults: true, hasViewedRecommendations: true }));
    await assertSucceeds(updateDoc(ref(), { currentStep: 5, updatedAt: new Date() }));   // same step: unchanged key
    const snap = (await backendView(STUDENT_A.uid)).users;
    await assertSucceeds(updateDoc(ref(), { ...snap, name: 'Full Save Same Step' }));   // full copy, step unchanged
    assert.equal(await stepOf(STUDENT_A.uid), 5);
  });

  it('a missing step (new profile) may be set to any valid step; a recorded one cannot be removed', async () => {
    for (let next = 1; next <= 5; next += 1) {
      await removeStep(STUDENT_B.uid);
      await assertSucceeds(updateDoc(ref(STUDENT_B), { currentStep: next }));
      assert.equal(await stepOf(STUDENT_B.uid), next);
    }
    await assertFails(updateDoc(ref(STUDENT_B), { currentStep: deleteField() }));
    assert.equal(await stepOf(STUDENT_B.uid), 5);
  });

  it('a malformed stored step is "not recorded": any valid step may replace it, and nothing else is widened', async () => {
    for (const malformed of ['5', 9, 0, -1, 2.5, true, null]) {
      await seedProfile(STUDENT_A.uid, { currentStep: malformed });
      await assertSucceeds(updateDoc(ref(), { currentStep: 1 }), JSON.stringify(malformed));
      assert.equal(await stepOf(STUDENT_A.uid), 1);
      await seedProfile(STUDENT_A.uid, { currentStep: malformed });
      await assertFails(updateDoc(ref(), { currentStep: 6 }));                     // still only 1-5
      await assertFails(updateDoc(ref(), { role: 'form_4_5' }));                   // other protections unchanged
    }
  });

  it('a malformed new step is denied, whatever the stored value', async () => {
    for (const stored of [undefined, 2, '5']) {
      if (stored === undefined) await removeStep(STUDENT_A.uid);
      else await seedProfile(STUDENT_A.uid, { currentStep: stored });
      for (const next of ['5', 6, 0, -1, 4.5, true, null, [5], { step: 5 }]) {
        if (next === stored) continue;                                // an unchanged value is no step change
        await assertFails(updateDoc(ref(), { currentStep: next }), `${JSON.stringify(stored)} -> ${JSON.stringify(next)}`);
      }
    }
  });

  it('other students, Admin-claim, signed-out and disabled clients cannot change any step', async () => {
    await seedProfile(STUDENT_B.uid, { currentStep: 2 });
    await assertFails(updateDoc(ref(STUDENT_A, STUDENT_B), { currentStep: 5 }));
    await assertFails(updateDoc(doc(adminDb(), 'users', STUDENT_B.uid), { currentStep: 5 }));
    await assertFails(updateDoc(doc(anonDb(), 'users', STUDENT_B.uid), { currentStep: 5 }));
    assert.equal(await stepOf(STUDENT_B.uid), 2);
    await setAccessRecord(STUDENT_A.uid, { state: 'disabled', version: 2 });
    await assertFails(updateDoc(ref(), { currentStep: 5 }));
    assert.equal(await stepOf(STUDENT_A.uid), 2);
  });

  it('creation and deletion stay as before: no step on create, no browser delete', async () => {
    const db = dbAs(NEW_STUDENT);
    await assertFails(setDoc(doc(db, 'users', NEW_STUDENT.uid), { ...registrationPayload(NEW_STUDENT), currentStep: 5 }));
    await assertSucceeds(setDoc(doc(db, 'users', NEW_STUDENT.uid), registrationPayload(NEW_STUDENT)));
    await assertSucceeds(updateDoc(doc(db, 'users', NEW_STUDENT.uid), { currentStep: 2 }));
    await assertFails(deleteDoc(doc(db, 'users', NEW_STUDENT.uid)));
    await assertFails(setDoc(doc(db, 'users', NEW_STUDENT.uid), registrationPayload(NEW_STUDENT)));   // no re-create
    assert.equal(await stepOf(NEW_STUDENT.uid), 2);
  });

  it('the app writers still work under the hardened rule (LOGIC-01 transaction, DATA-01 name save)', async () => {
    const tab = dbAs(STUDENT_A);
    const transactional = { db: tab, doc, runTransaction };
    await assertSucceeds(recordJourneyProgress(transactional, STUDENT_A.uid, JOURNEY_STEP.PREPARATION_PLAN_OPENED));
    await assertSucceeds(recordJourneyProgress(transactional, STUDENT_A.uid, JOURNEY_STEP.RECOMMENDATIONS_VIEWED,
      { hasViewedRecommendations: true }));
    await assertSucceeds(recordJourneyProgress(transactional, STUDENT_A.uid, JOURNEY_STEP.INTERESTS_CHOSEN,
      { chosenInterests: ['Engineering Technology'], hasCompletedProfile: true, updatedAt: new Date() }));
    const loaded = (await getDoc(doc(tab, 'users', STUDENT_A.uid))).data();
    await assertSucceeds(saveProfileEdits({ db: tab, doc, updateDoc }, STUDENT_A.uid, loaded, { ...loaded, name: 'Kept' }));
    const after = (await backendView(STUDENT_A.uid)).users;
    assert.equal(after.currentStep, 5);
    assert.equal(after.hasViewedRecommendations, true);
    assert.equal(after.name, 'Kept');
  });
});

// ------------------------------------------------------------------------------------------------------------------
// 23. M6-4: the journey writer (frontend/src/utils/journeyProgress.js) under the hardened rules. The rules judge a
// commit against the document as stored at commit time; when another tab raised the step after this transaction's read,
// the commit of the lower step is DENIED (permission-denied: no SDK retry). The helper then runs at most ONE recovery
// transaction that re-reads and recomputes; genuine denials stay denials. Deterministic interleaving: the other write
// happens inside the first callback, right after its read. `runs` = runTransaction calls (application level),
// `attempts` = callback runs (SDK level).
describe('23. Bounded race recovery of the journey writer under the hardened rules (M6-4)', () => {
  const seedProfile = (uid, fields) => testEnv.withSecurityRulesDisabled((context) =>
    updateDoc(doc(context.firestore(), 'users', uid), fields));
  const profileOf = async (uid) => (await backendView(uid)).users;
  // A runTransaction that performs `between()` once, after the first callback's read; counts runs and attempts.
  const instrumented = (between = null) => {
    const stats = { runs: 0, attempts: 0 };
    let done = false;
    const run = (db, body) => {
      stats.runs += 1;
      return runTransaction(db, async (transaction) => {
        stats.attempts += 1;
        return body({
          get: async (ref) => {
            const snapshot = await transaction.get(ref);
            if (between && !done) {
              done = true;
              await between();
            }
            return snapshot;
          },
          update: (ref, fields) => transaction.update(ref, fields),
        });
      });
    };
    return { stats, run };
  };
  const write = (db, run, uid, step, fields) => recordJourneyProgress({ db, doc, runTransaction: run }, uid, step, fields);
  const otherTabSets = (fields) => () => updateDoc(doc(dbAs(STUDENT_A), 'users', STUDENT_A.uid), fields);

  it('normal updates use one transaction: 3 -> 4, 4 -> 5, and 5 -> attempted 4 keeps 5 (nothing written)', async () => {
    for (const [start, step, fields, expected] of [
      [3, JOURNEY_STEP.RECOMMENDATIONS_VIEWED, { hasViewedRecommendations: true }, 4],
      [4, JOURNEY_STEP.PREPARATION_PLAN_OPENED, {}, 5],
      [5, JOURNEY_STEP.RECOMMENDATIONS_VIEWED, {}, 5]]) {
      await seedProfile(STUDENT_A.uid, { currentStep: start });
      const { stats, run } = instrumented();
      await assertSucceeds(write(dbAs(STUDENT_A), run, STUDENT_A.uid, step, fields));
      assert.equal((await profileOf(STUDENT_A.uid)).currentStep, expected);
      assert.deepEqual([stats.runs, stats.attempts], [1, 1], `${start}`);
    }
  });

  it('a second tab advances 3 -> 5 while this one writes 4: recovered, step 5 and the page field both saved', async () => {
    await seedProfile(STUDENT_A.uid, { currentStep: 3, hasCompletedPreparationPlan: false });
    const { stats, run } = instrumented(otherTabSets({ currentStep: 5 }));
    const written = await assertSucceeds(write(dbAs(STUDENT_A), run, STUDENT_A.uid, JOURNEY_STEP.RECOMMENDATIONS_VIEWED,
      { hasViewedRecommendations: true }));
    assert.deepEqual(written, { hasViewedRecommendations: true });
    assert.deepEqual([stats.runs, stats.attempts], [2, 2]);
    const after = await profileOf(STUDENT_A.uid);
    assert.equal(after.currentStep, 5);
    assert.equal(after.hasViewedRecommendations, true);
    assert.equal(after.hasCompletedPreparationPlan, false, 'LOGIC-02 flag untouched');
  });

  it('a second tab advances 1 -> 3 during interest selection: the interests are saved, step 3 is kept', async () => {
    await seedProfile(STUDENT_A.uid, { currentStep: 1 });
    const { stats, run } = instrumented(otherTabSets({ currentStep: 3 }));
    const interests = { chosenInterests: ['Engineering Technology'], hasCompletedProfile: true, updatedAt: new Date() };
    await assertSucceeds(write(dbAs(STUDENT_A), run, STUDENT_A.uid, JOURNEY_STEP.INTERESTS_CHOSEN, interests));
    assert.equal(stats.runs, 2);
    const after = await profileOf(STUDENT_A.uid);
    assert.equal(after.currentStep, 3);
    assert.deepEqual(after.chosenInterests, ['Engineering Technology']);
  });

  it('a concurrent update that does not change the step is the SDK\'s own retry (one transaction, two callback runs)', async () => {
    await seedProfile(STUDENT_A.uid, { currentStep: 3 });
    const { stats, run } = instrumented(otherTabSets({ name: 'Renamed Elsewhere' }));
    await assertSucceeds(write(dbAs(STUDENT_A), run, STUDENT_A.uid, JOURNEY_STEP.RECOMMENDATIONS_VIEWED,
      { hasViewedRecommendations: true }));
    assert.deepEqual([stats.runs, stats.attempts], [1, 2]);
    const after = await profileOf(STUDENT_A.uid);
    assert.equal(after.currentStep, 4);
    assert.equal(after.name, 'Renamed Elsewhere');
  });

  it('signed-out, cross-account and disabled writers are refused at the read and never retried', async () => {
    await seedProfile(STUDENT_B.uid, { currentStep: 2 });
    for (const [label, db, uid] of [['signed out', anonDb(), STUDENT_B.uid], ['other student', dbAs(STUDENT_A), STUDENT_B.uid],
      ['admin claim', adminDb(), STUDENT_B.uid]]) {
      const { stats, run } = instrumented();
      await assertFails(write(db, run, uid, JOURNEY_STEP.PREPARATION_PLAN_OPENED, {}));
      assert.equal(stats.runs, 1, label);
    }
    assert.equal((await profileOf(STUDENT_B.uid)).currentStep, 2);
    await setAccessRecord(STUDENT_A.uid, { state: 'disabled', version: 2 });
    const { stats, run } = instrumented();
    await assertFails(write(dbAs(STUDENT_A), run, STUDENT_A.uid, JOURNEY_STEP.PREPARATION_PLAN_OPENED, {}));
    assert.equal(stats.runs, 1);
    assert.equal((await profileOf(STUDENT_A.uid)).currentStep, 2);
  });

  it('an invalid field is refused: with a step raise one recovery re-reads and sends NO second write; without, no retry', async () => {
    const before = await profileOf(STUDENT_A.uid);                              // step 2
    const raise = instrumented();
    await assertFails(write(dbAs(STUDENT_A), raise.run, STUDENT_A.uid, JOURNEY_STEP.ASSESSMENT_COMPLETED,
      { chosenInterests: [] }));                                                 // invalid interests (rules)
    assert.deepEqual([raise.stats.runs, raise.stats.attempts], [2, 2], 'one recovery read; it raised the original denial');
    assert.deepEqual(await profileOf(STUDENT_A.uid), before);
    await seedProfile(STUDENT_A.uid, { currentStep: 5 });
    const same = instrumented();
    await assertFails(write(dbAs(STUDENT_A), same.run, STUDENT_A.uid, JOURNEY_STEP.RECOMMENDATIONS_VIEWED,
      { chosenInterests: [] }));
    assert.equal(same.stats.runs, 1, 'no step in the update: not retried');
  });

  it('retry exhaustion: if the recovery is refused too, the error surfaces; never a third transaction or false success', async () => {
    await seedProfile(STUDENT_A.uid, { currentStep: 3 });
    const { stats, run } = instrumented(async () => {
      await otherTabSets({ currentStep: 5 })();
      await setAccessRecord(STUDENT_A.uid, { state: 'disabled', version: 2 });   // disabled before the commit
    });
    await assertFails(write(dbAs(STUDENT_A), run, STUDENT_A.uid, JOURNEY_STEP.RECOMMENDATIONS_VIEWED,
      { hasViewedRecommendations: true }));
    assert.equal(stats.runs, 2, 'exactly one recovery transaction');
    const after = await profileOf(STUDENT_A.uid);
    assert.equal(after.currentStep, 5);
    assert.equal(after.hasViewedRecommendations, undefined, 'nothing reported or stored as saved');
  });

  it('a missing profile is reported unchanged, without a retry', async () => {
    const { stats, run } = instrumented();
    await assert.rejects(write(dbAs(NEW_STUDENT), run, NEW_STUDENT.uid, JOURNEY_STEP.PREPARATION_PLAN_OPENED, {}),
      JourneyProfileMissingError);
    assert.equal(stats.runs, 1);
    assert.equal(await profileOf(NEW_STUDENT.uid), null);
  });

  it('DATA-01 and LOGIC-02 hold after a recovered race: a name-only save works, the legacy flag is untouched', async () => {
    await seedProfile(STUDENT_A.uid, { currentStep: 4, hasCompletedPreparationPlan: true });
    const { run } = instrumented(otherTabSets({ currentStep: 5 }));
    await assertSucceeds(write(dbAs(STUDENT_A), run, STUDENT_A.uid, JOURNEY_STEP.RECOMMENDATIONS_VIEWED,
      { hasViewedRecommendations: true }));
    const tab = dbAs(STUDENT_A);
    const loaded = (await getDoc(doc(tab, 'users', STUDENT_A.uid))).data();
    await assertSucceeds(saveProfileEdits({ db: tab, doc, updateDoc }, STUDENT_A.uid, loaded, { ...loaded, name: 'After Race' }));
    await assertSucceeds(write(tab, runTransaction, STUDENT_A.uid, JOURNEY_STEP.PREPARATION_PLAN_OPENED, {}));
    const after = await profileOf(STUDENT_A.uid);
    assert.deepEqual([after.currentStep, after.hasCompletedPreparationPlan, after.name, after.hasViewedRecommendations],
      [5, true, 'After Race', true]);
  });
});
