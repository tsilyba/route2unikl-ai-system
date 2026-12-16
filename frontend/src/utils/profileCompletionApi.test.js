// frontend/src/utils/profileCompletionApi.test.js — node --test src/utils/profileCompletionApi.test.js
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
  COMPLETE_PROFILE_PATH, PROFILE_MESSAGES, PROFILE_STATUS_PATH, completeProfile, fetchProfileStatus, profileCompletionResult,
  validateProfileInput,
} from './profileCompletionApi.js';

const response = (status, body) => ({ ok: status >= 200 && status < 300, status, json: async () => body });
const read = (relative) => readFileSync(new URL(relative, import.meta.url), 'utf8');

test('the status is read from the backend and never guessed', async () => {
  const calls = [];
  const request = async (path, init) => { calls.push([path, init.method]); return response(200, { profile: 'missing' }); };
  assert.equal(await fetchProfileStatus(request), 'missing');
  assert.deepEqual(calls, [[PROFILE_STATUS_PATH, 'GET']]);
  assert.equal(await fetchProfileStatus(async () => response(200, { profile: 'maybe' })), null);
  assert.equal(await fetchProfileStatus(async () => response(503, {})), null);
  assert.equal(await fetchProfileStatus(async () => { throw new Error('signed out'); }), null);
});

test('only the name and the student type are sent; the email and uid never are', async () => {
  const sent = [];
  const request = async (path, init) => { sent.push([path, JSON.parse(init.body)]); return response(201, { status: 'profile_completed' }); };
  const result = await completeProfile(request, { name: '  Aina  ', role: 'form_4_5', email: 'x@example.test', uid: 'u' });
  assert.deepEqual(result, { ok: true, message: PROFILE_MESSAGES.success });
  assert.deepEqual(sent, [[COMPLETE_PROFILE_PATH, { name: 'Aina', role: 'form_4_5' }]]);
  for (const bad of [{ name: '', role: 'spm_leaver' }, { name: 'A', role: 'admin' }, { name: 'x'.repeat(101), role: 'spm_leaver' },
    { name: 'A\u0007', role: 'spm_leaver' }]) {
    assert.equal(validateProfileInput(bad), null, JSON.stringify(bad));
    assert.deepEqual(await completeProfile(async () => assert.fail('no request'), bad), { ok: false, message: PROFILE_MESSAGES.invalid });
  }
});

test('backend answers map to messages', () => {
  assert.equal(profileCompletionResult(409, { code: 'PROFILE_EXISTS' }).ok, true, 'an existing profile is not an error');
  assert.equal(profileCompletionResult(429, {}).message, PROFILE_MESSAGES.rateLimited);
  assert.equal(profileCompletionResult(404, {}).message, PROFILE_MESSAGES.notAvailable);
  assert.equal(profileCompletionResult(403, { code: 'PROFILE_NOT_REQUIRED' }).message, PROFILE_MESSAGES.notAvailable);
  assert.equal(profileCompletionResult(503, {}).message, PROFILE_MESSAGES.unavailable);
});

test('the page, route and dashboard prompt: students only, never administrators', () => {
  const page = read('../pages/user/CompleteProfile.jsx');
  assert.match(page, /hasAdminClaim\(user\)/);
  assert.match(page, /navigate\('\/admin\/dashboard'/);
  assert.match(page, /capabilities\?\.backendRegistration !== true/);
  assert.doesNotMatch(page, /setDoc|addDoc|updateDoc/, 'no browser profile write');
  assert.match(read('../App.jsx'), /path="\/complete-profile" element=\{<CompleteProfile \/>\}/);
  const dashboard = read('../pages/user/Dashboard.jsx');
  assert.match(dashboard, /hasAdminClaim\(user\)/);
  assert.match(dashboard, /to="\/complete-profile"/);
});

test('App Check (M6-3D): the token is sent where required; without one nothing is sent', async () => {
  const sent = [];
  const request = async (path, init) => { sent.push(init.headers); return response(201, {}); };
  const input = { name: 'Aina', role: 'form_4_5' };
  assert.equal((await completeProfile(request, input)).ok, true);
  assert.equal((await completeProfile(request, input, { required: true, getToken: async () => 'tok' })).ok, true);
  assert.deepEqual(sent, [{}, { 'X-Firebase-AppCheck': 'tok' }]);
  for (const getToken of [null, async () => { throw new Error('down'); }]) {
    assert.deepEqual(await completeProfile(request, input, { required: true, getToken }),
      { ok: false, message: PROFILE_MESSAGES.protectionUnavailable });
  }
  assert.equal(sent.length, 2, 'no request without a required token');
});
