// frontend/src/utils/emailVerification.test.js — node --test src/utils/emailVerification.test.js
//
// The Profile page's email-verification badge reflects ONLY Firebase Authentication's User.emailVerified:
// "Verified" for the strict boolean true, "Not verified" for false, and no badge for a missing user or any other value.
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { EMAIL_VERIFICATION, emailVerificationBadge, emailVerificationState } from './emailVerification.js';

describe('email verification state', () => {
  test('a verified account (emailVerified === true) is verified', () => {
    assert.equal(emailVerificationState({ uid: 'u1', emailVerified: true }), EMAIL_VERIFICATION.verified);
    assert.deepEqual(emailVerificationBadge(EMAIL_VERIFICATION.verified), { label: 'Verified', tone: 'verified' });
  });

  test('an unverified account (emailVerified === false) is shown as not verified', () => {
    assert.equal(emailVerificationState({ uid: 'u2', emailVerified: false }), EMAIL_VERIFICATION.unverified);
    assert.deepEqual(emailVerificationBadge(EMAIL_VERIFICATION.unverified), { label: 'Not verified', tone: 'unverified' });
  });

  test('a missing user (still loading or signed out) is unknown and shows no badge', () => {
    for (const user of [null, undefined]) {
      assert.equal(emailVerificationState(user), EMAIL_VERIFICATION.unknown);
    }
    assert.equal(emailVerificationBadge(EMAIL_VERIFICATION.unknown), null);
  });

  test('nothing but the strict boolean true is ever "Verified"', () => {
    for (const value of ['true', 1, 'yes', {}, [], undefined, null]) {
      const state = emailVerificationState({ uid: 'u3', emailVerified: value });
      assert.equal(state, EMAIL_VERIFICATION.unknown, `emailVerified=${JSON.stringify(value)}`);
      assert.equal(emailVerificationBadge(state), null);
    }
    assert.equal(emailVerificationState('signed-in'), EMAIL_VERIFICATION.unknown);
  });
});

describe('Profile page uses the Firebase state for the badge', () => {
  const profile = readFileSync(new URL('../pages/user/Profile.jsx', import.meta.url), 'utf8');

  test('the badge comes from emailVerificationState(user) with user = auth.currentUser', () => {
    assert.match(profile, /const user = auth\.currentUser;/);
    assert.match(profile, /const emailBadge = emailVerificationBadge\(emailVerificationState\(user\)\);/);
  });

  test('"Verified" is never rendered unconditionally', () => {
    assert.ok(!/>\s*Verified\s*</.test(profile), 'no hard-coded Verified text');
    assert.ok(!/<\/span>\s*Verified/.test(profile), 'no hard-coded Verified text after the check mark');
    assert.match(profile, /\{emailBadge\?\.tone === 'verified' && \(/);
    assert.match(profile, /\{emailBadge\?\.tone === 'unverified' && \(/);
  });
});
