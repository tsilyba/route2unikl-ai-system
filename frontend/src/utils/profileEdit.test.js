// frontend/src/utils/profileEdit.test.js — node --test src/utils/profileEdit.test.js
//
// M6-4 DATA-01: the Profile page writes only the student's changed `name`, never the document it loaded. Behaviour
// tests of the helper (with a recording updateDoc) and source checks of how Profile.jsx uses it. The same helper runs
// against the real Firestore emulator and rules in firestore-tests (section 21).
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { PROFILE_EDITABLE_FIELDS, profileEditUpdate, saveProfileEdits } from './profileEdit.js';

const LOADED = {                       // the profile as the page read it (step 2)
  name: 'Fictional Student', email: 'fictional@example.test', role: 'spm_leaver', createdAt: '2026-11-01',
  chosenInterests: ['Computing'], currentStep: 2, hasCompletedProfile: true, hasUploadedResults: true,
  hasCompletedPreparationPlan: true, legacyNote: 'older app field',
};

const recorder = () => {
  const calls = [];
  return {
    calls,
    firestore: {
      db: 'db',
      doc: (db, collection, id) => `${collection}/${id}`,
      updateDoc: async (ref, fields) => { calls.push([ref, fields]); },
    },
  };
};

describe('profileEditUpdate (pure)', () => {
  test('the Profile editor owns only the name', () => {
    assert.deepEqual(PROFILE_EDITABLE_FIELDS, ['name']);
  });

  test('only a changed name is written; every other field of the edited copy is ignored', () => {
    const edited = { ...LOADED, name: 'New Name', currentStep: 1, role: 'form_4_5', hasViewedRecommendations: false,
      chosenInterests: [], extra: 'x' };
    assert.deepEqual(profileEditUpdate(LOADED, edited), { name: 'New Name' });
  });

  test('an unchanged profile produces no update', () => {
    assert.deepEqual(profileEditUpdate(LOADED, { ...LOADED }), {});
    assert.deepEqual(profileEditUpdate(LOADED, {}), {});
    assert.deepEqual(profileEditUpdate(null, null), {});
  });

  test('a missing profile (page defaults) with an unchanged empty name produces no update', () => {
    const empty = { name: '', email: '', role: '' };
    assert.deepEqual(profileEditUpdate(empty, { ...empty }), {});
    assert.deepEqual(profileEditUpdate(empty, { ...empty, name: 'Typed' }), { name: 'Typed' });
  });
});

describe('saveProfileEdits (behaviour)', () => {
  test('a name edit writes { name } only, to the signed-in student\'s document', async () => {
    const { calls, firestore } = recorder();
    assert.deepEqual(await saveProfileEdits(firestore, 'uid-1', LOADED, { ...LOADED, name: 'New Name' }),
      { name: 'New Name' });
    assert.deepEqual(calls, [['users/uid-1', { name: 'New Name' }]]);
  });

  test('saving an unchanged profile performs no write at all', async () => {
    const { calls, firestore } = recorder();
    assert.deepEqual(await saveProfileEdits(firestore, 'uid-1', LOADED, { ...LOADED }), {});
    assert.deepEqual(calls, []);
  });

  test('a failed write rejects (the page reports it as before)', async () => {
    const failing = { db: 'db', doc: () => 'users/x', updateDoc: async () => { throw new Error('not-found'); } };
    await assert.rejects(saveProfileEdits(failing, 'x', LOADED, { ...LOADED, name: 'N' }), /not-found/);
  });
});

describe('Profile.jsx uses the field-scoped save (DATA-01)', () => {
  const PROFILE = readFileSync(new URL('../pages/user/Profile.jsx', import.meta.url), 'utf8')
    .split(/\r?\n/).filter((line) => !/^\s*\/\//.test(line)).join('\n');

  test('the loaded document is never written back', () => {
    assert.doesNotMatch(PROFILE, /updateDoc\(\s*docRef/);
    assert.doesNotMatch(PROFILE, /setDoc\(/);
    assert.equal((PROFILE.match(/updateDoc\(/g) ?? []).length, 0, 'no direct updateDoc call');
    assert.match(PROFILE, /saveProfileEdits\(\{ db, doc, updateDoc \}, user\.uid, loadedProfile, userData\)/);
  });

  test('the loaded snapshot is kept separately and refreshed after a save', () => {
    assert.match(PROFILE, /setUserData\(docSnap\.data\(\)\);\s*setLoadedProfile\(docSnap\.data\(\)\);/);
    assert.match(PROFILE, /setLoadedProfile\(\{ \.\.\.loadedProfile, \.\.\.written \}\)/);
  });

  test('success and error handling stay as before; an unchanged save says so', () => {
    assert.match(PROFILE, /alert\(Object\.keys\(written\)\.length \? "Profile updated successfully! ✨" : "No changes to save\."\)/);
    assert.match(PROFILE, /console\.error\("Error updating profile:", error\)/);
  });
});
