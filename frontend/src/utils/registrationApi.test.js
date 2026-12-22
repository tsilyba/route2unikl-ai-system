// frontend/src/utils/registrationApi.test.js
//
// Trusted backend registration from the browser (local emulator mode). fetch is a fake:
// no browser, Firebase, backend or network. Run from the frontend folder:
//   node --test src/utils/registrationApi.test.js
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import {
  PASSWORD_MAX_LENGTH,
  PASSWORD_MESSAGES,
  PASSWORD_MIN_LENGTH,
  REGISTRATION_MESSAGES,
  REGISTRATION_PATH,
  hasControlCharacter,
  isPasswordLengthValid,
  passwordValidationMessage,
  registerThroughBackend,
  registerWithPlan,
  registrationResult,
} from './registrationApi.js';
import {
  REGISTRATION_PLANS,
  REGISTRATION_UNAVAILABLE_MESSAGE,
  capabilitiesFor,
  registrationPlan,
} from './environmentCapabilities.js';

const FORM = Object.freeze({
  name: 'Ali Bin Abu <script>',
  email: 'student-secret-address@example.test',
  password: 'Pw-not-a-real-password-123',
  role: 'form_4_5',
});

// A fake fetch that records its calls and answers with the given status and body.
const fakeFetch = (status, body, { invalidJson = false } = {}) => {
  const calls = [];
  const fetchImpl = async (url, init) => {
    calls.push({ url, init });
    return {
      status,
      json: async () => {
        if (invalidJson) throw new SyntaxError('Unexpected token');
        return body;
      },
    };
  };
  return { calls, fetchImpl };
};

// No message may repeat anything the student typed.
const assertNoInputEchoed = (message) => {
  for (const value of [FORM.name, FORM.email, FORM.password, 'student-secret-address', 'Pw-not-a-real']) {
    assert.ok(!message.includes(value), `message echoes input: ${message}`);
  }
};

describe('registerThroughBackend', () => {
  test('posts the four form fields as JSON to the registration route, without credentials', async () => {
    const { calls, fetchImpl } = fakeFetch(201, { status: 'registered' });
    const result = await registerThroughBackend('http://localhost:8000', FORM, fetchImpl);

    assert.deepEqual(result, { ok: true, message: REGISTRATION_MESSAGES.success });
    assert.equal(calls.length, 1);
    assert.equal(REGISTRATION_PATH, '/api/account/register');
    assert.equal(calls[0].url, 'http://localhost:8000/api/account/register');
    assert.equal(calls[0].init.method, 'POST');
    assert.deepEqual(calls[0].init.headers, { 'Content-Type': 'application/json' });
    assert.deepEqual(JSON.parse(calls[0].init.body), FORM);
    assert.equal(calls[0].init.credentials, undefined);
  });

  test('both student roles are sent unchanged', async () => {
    for (const role of ['spm_leaver', 'form_4_5']) {
      const { calls, fetchImpl } = fakeFetch(201, { status: 'registered' });
      await registerThroughBackend('http://localhost:8000', { ...FORM, role }, fetchImpl);
      assert.equal(JSON.parse(calls[0].init.body).role, role);
    }
  });

  test('a network failure resolves to a message and never rejects', async () => {
    const fetchImpl = async () => {
      throw new TypeError(`Failed to fetch ${FORM.password}`);
    };
    const result = await registerThroughBackend('http://localhost:8000', FORM, fetchImpl);
    assert.deepEqual(result, { ok: false, message: REGISTRATION_MESSAGES.network });
  });

  test('an unreadable response body falls back to the status', async () => {
    const created = fakeFetch(201, null, { invalidJson: true });
    assert.equal((await registerThroughBackend('', FORM, created.fetchImpl)).ok, true);
    const failed = fakeFetch(500, null, { invalidJson: true });
    assert.deepEqual(await registerThroughBackend('', FORM, failed.fetchImpl),
      { ok: false, message: REGISTRATION_MESSAGES.failed });
  });

  test('backend error answers become friendly messages without the input', async () => {
    const cases = [
      [409, { code: 'EMAIL_IN_USE' }, REGISTRATION_MESSAGES.emailInUse],
      [503, { code: 'REGISTRATION_INCOMPLETE' }, REGISTRATION_MESSAGES.incomplete],
      [503, { code: 'REGISTRATION_UNAVAILABLE' }, REGISTRATION_MESSAGES.unavailable],
      [404, { detail: 'Not Found' }, REGISTRATION_MESSAGES.notAvailable],
      [413, { code: 'INVALID_REGISTRATION' }, REGISTRATION_MESSAGES.tooLarge],
    ];
    for (const [status, body, message] of cases) {
      const { fetchImpl } = fakeFetch(status, body);
      const result = await registerThroughBackend('', FORM, fetchImpl);
      assert.deepEqual(result, { ok: false, message }, `${status}`);
      assertNoInputEchoed(result.message);
    }
  });
});

// Regression for browser check M5 (26 Nov 2026): the 6–128 character password rule at its boundaries.
describe('password length (6 to 128 characters)', () => {
  const PASSWORD_MESSAGE = 'Please check your password (6 to 128 characters).';
  const passwordOf = (length) => 'Zq9-'.repeat(40).slice(0, length);
  const EMOJI = '\u{1F600}'; // one character (code point), two UTF-16 units

  test('matches the backend limits', () => {
    assert.equal(PASSWORD_MIN_LENGTH, 6);
    assert.equal(PASSWORD_MAX_LENGTH, 128);
  });

  test('5 and 129 characters are refused before any request, without echoing the password', async () => {
    for (const password of [passwordOf(5), passwordOf(129), '', EMOJI.repeat(129)]) {
      const { calls, fetchImpl } = fakeFetch(201, { status: 'registered' });
      const result = await registerThroughBackend('http://localhost:8000', { ...FORM, password }, fetchImpl);
      assert.deepEqual(result, { ok: false, message: PASSWORD_MESSAGE }, `length ${Array.from(password).length}`);
      assert.equal(calls.length, 0, 'no request is sent');
      if (password) assert.ok(!result.message.includes(password));
    }
  });

  test('6 and 128 characters are sent exactly as typed', async () => {
    for (const password of [passwordOf(6), passwordOf(128), 'ab cd1', EMOJI.repeat(128)]) {
      const { calls, fetchImpl } = fakeFetch(201, { status: 'registered' });
      const result = await registerThroughBackend('http://localhost:8000', { ...FORM, password }, fetchImpl);
      assert.equal(result.ok, true, `length ${Array.from(password).length}`);
      assert.equal(JSON.parse(calls[0].init.body).password, password, 'not trimmed or changed');
    }
  });

  test('length is counted in characters (code points), not UTF-16 units', () => {
    assert.equal(EMOJI.repeat(128).length, 256);
    assert.equal(isPasswordLengthValid(EMOJI.repeat(128)), true);
    assert.equal(isPasswordLengthValid(EMOJI.repeat(5)), false);
  });

  test('spaces count towards the length and are never trimmed', async () => {
    // The M5 input (a leading TAB plus 5 characters) is refused since the JL9 control-character rule
    // (see the next describe block); ordinary spaces are kept.
    assert.equal(isPasswordLengthValid(` ${passwordOf(4)} `), true);
    assert.equal(isPasswordLengthValid(`   ${passwordOf(2)}`), false);
    for (const password of [` ${passwordOf(5)}`, `${passwordOf(5)} `, 'Test 123']) {
      const { calls, fetchImpl } = fakeFetch(201, { status: 'registered' });
      await registerThroughBackend('http://localhost:8000', { ...FORM, password }, fetchImpl);
      assert.equal(JSON.parse(calls[0].init.body).password, password, 'sent exactly as typed');
    }
  });

  test('a missing or non-string password is refused', () => {
    for (const password of [undefined, null, 123456, ['abcdef']]) {
      assert.equal(isPasswordLengthValid(password), false, String(password));
      assert.equal(passwordValidationMessage(password), PASSWORD_MESSAGES.length, String(password));
    }
  });
});

// JL9 (26 Nov 2026): passwords containing Unicode control characters (category Cc) are refused on both
// registration paths (Register.jsx calls passwordValidationMessage before either path sends anything).
describe('hidden control characters', () => {
  const CONTROL_PASSWORDS = [
    '\tTest1', // the M5 input: a leading TAB
    'Test1\t',
    'Test\n123', // line feed
    'Test\r123', // carriage return
    'Test\r\n123',
    'Test\u007f123', // DEL
    '\u0000Test123', // NUL
    'Test\u001b123', // ESC
    'Test\u0085123', // NEL (C1 control)
    'Test\u009f123', // last C1 control
  ];

  test('the owner cases', () => {
    assert.equal(passwordValidationMessage('Test1'), PASSWORD_MESSAGES.length); // 5 characters
    assert.equal(passwordValidationMessage('Test123'), null); // 7 characters
    assert.equal(passwordValidationMessage('\tTest1'), PASSWORD_MESSAGES.control); // TAB + Test1
    assert.equal(passwordValidationMessage('Test\n123'), PASSWORD_MESSAGES.control);
    assert.equal(passwordValidationMessage('Test\r123'), PASSWORD_MESSAGES.control);
    assert.equal(passwordValidationMessage('Test 123'), null); // an internal space is ordinary
  });

  test('every control character is refused with the generic message, before any request', async () => {
    assert.equal(PASSWORD_MESSAGES.control, 'Password cannot contain hidden control characters.');
    for (const password of CONTROL_PASSWORDS) {
      assert.equal(hasControlCharacter(password), true, JSON.stringify(password));
      const { calls, fetchImpl } = fakeFetch(201, { status: 'registered' });
      const result = await registerThroughBackend('http://localhost:8000', { ...FORM, password }, fetchImpl);
      assert.deepEqual(result, { ok: false, message: PASSWORD_MESSAGES.control }, JSON.stringify(password));
      assert.equal(calls.length, 0, 'no registration request');
      assert.ok(!result.message.includes(password) && !result.message.includes('Test'));
    }
  });

  test('every code point in category Cc is refused, and its printable neighbours are not', () => {
    for (let code = 0x00; code <= 0x1f; code += 1) {
      assert.equal(hasControlCharacter(`Test${String.fromCodePoint(code)}12`), true, code.toString(16));
    }
    for (let code = 0x7f; code <= 0x9f; code += 1) {
      assert.equal(hasControlCharacter(`Test${String.fromCodePoint(code)}12`), true, code.toString(16));
    }
    for (const neighbour of [' ', '~', ' ', '¡']) {
      assert.equal(passwordValidationMessage(`Test${neighbour}12`), null, JSON.stringify(neighbour));
    }
  });

  test('control characters are refused even when the length is also wrong, with the control message', () => {
    assert.equal(passwordValidationMessage('\tTest'), PASSWORD_MESSAGES.control); // 5 characters
    assert.equal(passwordValidationMessage(`\t${'a'.repeat(128)}`), PASSWORD_MESSAGES.control); // 129
  });

  test('128 and 129 characters', () => {
    assert.equal(passwordValidationMessage('a'.repeat(128)), null);
    assert.equal(passwordValidationMessage('a'.repeat(129)), PASSWORD_MESSAGES.length);
  });
});

describe('registrationResult', () => {
  test('only 201 is success', () => {
    assert.equal(registrationResult(201, { status: 'registered' }).ok, true);
    for (const status of [200, 202, 204, 400, 401, 403, 409, 422, 429, 500, 503]) {
      assert.equal(registrationResult(status, { status: 'registered' }).ok, false, `${status}`);
    }
  });

  test('invalid fields are named, never their values', () => {
    const { ok, message } = registrationResult(422, { code: 'INVALID_REGISTRATION', fields: ['email', 'password'] });
    assert.equal(ok, false);
    assert.equal(message, 'Please check your email address, password (6 to 128 characters).');
    assertNoInputEchoed(message);
  });

  test('unknown or missing field names give a general message', () => {
    const general = 'Please check the registration details and try again.';
    assert.equal(registrationResult(422, { fields: [FORM.password, '__proto__'] }).message, general);
    assert.equal(registrationResult(422, { fields: 'email' }).message, general);
    assert.equal(registrationResult(422, null).message, general);
  });

  test('a 409 without the expected code is not reported as an existing account', () => {
    assert.equal(registrationResult(409, null).message, REGISTRATION_MESSAGES.failed);
  });

  test('any other answer is a generic failure', () => {
    for (const [status, body] of [[500, { detail: FORM.email }], [400, null], [0, undefined]]) {
      assert.deepEqual(registrationResult(status, body), { ok: false, message: REGISTRATION_MESSAGES.failed });
    }
  });

  test('no message repeats the input', () => {
    for (const message of Object.values(REGISTRATION_MESSAGES)) assertNoInputEchoed(message);
  });
});

// ---------------------------------------------------------------------------------------------
// registerWithPlan (M3D-0B.2 Step 2a). Every dependency is a recording mock: no Firebase, no backend,
// no network. The calls array is the proof of which path ran, and of what never ran.
// ---------------------------------------------------------------------------------------------
const NEW_USER = Object.freeze({ uid: 'uid-synthetic-0001', email: 'normalised-address@example.test' });

const recordingDeps = ({ backendResult, backendThrows, createError, writeError } = {}) => {
  const calls = [];
  const deps = {
    registerThroughBackend: async (form) => {
      calls.push(['registerThroughBackend', form]);
      if (backendThrows) throw backendThrows;
      return backendResult ?? { ok: true, message: REGISTRATION_MESSAGES.success };
    },
    createBrowserAccount: async (email, password) => {
      calls.push(['createBrowserAccount', email, password]);
      if (createError !== undefined) throw createError;
      return NEW_USER;
    },
    writeBrowserProfile: async (uid, profile) => {
      calls.push(['writeBrowserProfile', uid, profile]);
      if (writeError !== undefined) throw writeError;
    },
  };
  return { calls, deps };
};

const UNAVAILABLE = Object.freeze({ ok: false, message: REGISTRATION_UNAVAILABLE_MESSAGE });

describe('registerWithPlan: unavailable and unknown plans', () => {
  test('call no dependency at all and return the unavailable message', async () => {
    const plans = [REGISTRATION_PLANS.unavailable, undefined, null, '', 'Backend', 'BROWSER', ' browser', 'backend ',
      'emulator', 'staging', 'production', 'constructor', '__proto__', 'toString', 1, true, {}, ['backend']];
    for (const plan of plans) {
      const { calls, deps } = recordingDeps();
      assert.deepEqual(await registerWithPlan(plan, FORM, deps), UNAVAILABLE, String(plan));
      assert.deepEqual(calls, [], `no dependency may run for plan ${String(plan)}`);
    }
  });

  test('an unavailable Firebase cannot reach backend registration, account creation or the profile write', async () => {
    // M5-2: staging uses the backend registration plan (the backend's staging policy decides whether it exists).
    assert.equal(registrationPlan(capabilitiesFor('staging')), REGISTRATION_PLANS.backend);
    for (const environment of [null, undefined, 'Production', 'Staging']) {
      const plan = registrationPlan(capabilitiesFor(environment));
      assert.equal(plan, REGISTRATION_PLANS.unavailable);
      const { calls, deps } = recordingDeps();
      assert.deepEqual(await registerWithPlan(plan, FORM, deps), UNAVAILABLE);
      assert.deepEqual(calls, []);
    }
  });

  test('a plan whose dependencies are missing calls nothing', async () => {
    const { calls, deps } = recordingDeps();
    assert.deepEqual(await registerWithPlan(REGISTRATION_PLANS.backend, FORM, {}), UNAVAILABLE);
    assert.deepEqual(await registerWithPlan(REGISTRATION_PLANS.browser, FORM, { createBrowserAccount: deps.createBrowserAccount }), UNAVAILABLE);
    assert.deepEqual(await registerWithPlan(REGISTRATION_PLANS.browser, FORM, { writeBrowserProfile: deps.writeBrowserProfile }), UNAVAILABLE);
    assert.deepEqual(await registerWithPlan(REGISTRATION_PLANS.browser, FORM), UNAVAILABLE);
    assert.deepEqual(calls, []);
  });

  test('the unavailable message repeats no input and names no project', () => {
    assertNoInputEchoed(REGISTRATION_UNAVAILABLE_MESSAGE);
    for (const word of ['route2unikl', 'demo-', 'staging', 'emulator', 'production', 'VITE_']) {
      assert.ok(!REGISTRATION_UNAVAILABLE_MESSAGE.includes(word), word);
    }
  });
});

describe('registerWithPlan: emulator (backend plan)', () => {
  test('emulator capabilities select the backend plan', () => {
    assert.equal(registrationPlan(capabilitiesFor('emulator')), REGISTRATION_PLANS.backend);
  });

  test('only the backend registration runs, with exactly the four form fields, and its answer is returned unchanged', async () => {
    for (const backendResult of [
      { ok: true, message: REGISTRATION_MESSAGES.success },
      { ok: false, message: REGISTRATION_MESSAGES.emailInUse },
      { ok: false, message: REGISTRATION_MESSAGES.network },
    ]) {
      const { calls, deps } = recordingDeps({ backendResult });
      assert.equal(await registerWithPlan(REGISTRATION_PLANS.backend, FORM, deps), backendResult);
      assert.deepEqual(calls, [['registerThroughBackend', { name: FORM.name, email: FORM.email, password: FORM.password, role: FORM.role }]]);
    }
  });

  test('the existing backend client still makes exactly one POST to the registration route', async () => {
    const { calls: fetchCalls, fetchImpl } = fakeFetch(201, { uid: 'u1' });
    const { calls, deps } = recordingDeps();
    const result = await registerWithPlan(REGISTRATION_PLANS.backend, FORM, {
      ...deps,
      registerThroughBackend: (form) => registerThroughBackend('http://127.0.0.1:8000', form, fetchImpl),
    });
    assert.deepEqual(result, { ok: true, message: REGISTRATION_MESSAGES.success });
    assert.equal(fetchCalls.length, 1);
    assert.equal(fetchCalls[0].url, `http://127.0.0.1:8000${REGISTRATION_PATH}`);
    assert.deepEqual(calls, [], 'no browser account or profile write on the backend plan');
  });

  test('a throwing backend dependency resolves to the generic failure and never reaches the browser path', async () => {
    const { calls, deps } = recordingDeps({ backendThrows: new Error(`boom ${FORM.password}`) });
    const result = await registerWithPlan(REGISTRATION_PLANS.backend, FORM, deps);
    assert.deepEqual(result, { ok: false, message: REGISTRATION_MESSAGES.failed });
    assert.deepEqual(calls.map(([name]) => name), ['registerThroughBackend']);
  });
});

describe('registerWithPlan: the browser plan (implementation kept; production no longer selects it, M6-4 P0A; mocks only)', () => {
  test('production capabilities select NO registration plan (M6-4 P0A)', () => {
    assert.equal(registrationPlan(capabilitiesFor('production')), REGISTRATION_PLANS.unavailable);
  });

  test('creates the account, then writes users/{uid} with the same fields as before, and never calls the backend', async () => {
    const { calls, deps } = recordingDeps();
    const before = Date.now();
    const result = await registerWithPlan(REGISTRATION_PLANS.browser, FORM, deps);
    assert.deepEqual(result, { ok: true, message: REGISTRATION_MESSAGES.success });
    assert.equal(REGISTRATION_MESSAGES.success, 'Registration Successful! Please login.');
    assert.deepEqual(calls.map(([name]) => name), ['createBrowserAccount', 'writeBrowserProfile']);
    assert.deepEqual(calls[0], ['createBrowserAccount', FORM.email, FORM.password]);
    const [, uid, profile] = calls[1];
    assert.equal(uid, NEW_USER.uid);
    assert.deepEqual(Object.keys(profile), ['name', 'email', 'role', 'createdAt']);
    assert.equal(profile.name, FORM.name);
    assert.equal(profile.email, NEW_USER.email, 'the email comes from the created account, as before');
    assert.equal(profile.role, FORM.role);
    assert.ok(profile.createdAt instanceof Date);
    assert.ok(profile.createdAt.getTime() >= before && profile.createdAt.getTime() <= Date.now());
    assert.ok(!('password' in profile));
  });

  test('an account-creation failure writes no profile and keeps the error message, as before', async () => {
    const error = new Error('Firebase: Error (auth/email-already-in-use).');
    const { calls, deps } = recordingDeps({ createError: error });
    const result = await registerWithPlan(REGISTRATION_PLANS.browser, FORM, deps);
    assert.deepEqual(result, { ok: false, message: error.message, error });
    assert.deepEqual(calls.map(([name]) => name), ['createBrowserAccount']);
  });

  test('a profile-write failure (partial registration) keeps the error message, as before', async () => {
    const error = new Error('Missing or insufficient permissions.');
    const { calls, deps } = recordingDeps({ writeError: error });
    const result = await registerWithPlan(REGISTRATION_PLANS.browser, FORM, deps);
    assert.deepEqual(result, { ok: false, message: error.message, error });
    assert.deepEqual(calls.map(([name]) => name), ['createBrowserAccount', 'writeBrowserProfile']);
  });

  test('an unexpected failure without a usable message, or one repeating the password, gets the generic message', async () => {
    for (const thrown of ['a string', null, 42, new Error(''), new Error(`bad password ${FORM.password}`), { message: 'not an Error' }]) {
      const { deps } = recordingDeps({ createError: thrown });
      const result = await registerWithPlan(REGISTRATION_PLANS.browser, FORM, deps);
      assert.equal(result.ok, false);
      assert.equal(result.message, REGISTRATION_MESSAGES.failed, String(thrown));
      assertNoInputEchoed(result.message);
    }
  });

  test('an invalid password is refused before any account is created', async () => {
    for (const [password, message] of [['12345', PASSWORD_MESSAGES.length], ['pass\tword', PASSWORD_MESSAGES.control], [undefined, PASSWORD_MESSAGES.length]]) {
      const { calls, deps } = recordingDeps();
      const result = await registerWithPlan(REGISTRATION_PLANS.browser, { ...FORM, password }, deps);
      assert.deepEqual(result, { ok: false, message });
      assert.deepEqual(calls, []);
    }
  });
});

// ------------------------------------------------------------------ M6-2 registration protection
test('rate limiting and failed bot verification have their own messages (codes only)', async () => {
  const { registrationResult: result, REGISTRATION_MESSAGES: M } = await import('./registrationApi.js');
  assert.equal(result(429, { code: 'REGISTRATION_RATE_LIMITED' }).message, M.rateLimited);
  assert.equal(result(403, { code: 'REGISTRATION_VERIFICATION_FAILED' }).message, M.verification);
  assert.equal(result(503, { code: 'REGISTRATION_PROTECTION_NOT_CONFIGURED' }).message, M.unavailable);
});

test('App Check (M6-3D): no token in the emulator; the token is attached where required; no token, no request', async () => {
  const { registerThroughBackend: register, APP_CHECK_HEADER, appCheckHeaders, REGISTRATION_MESSAGES: M } =
    await import('./registrationApi.js');
  const seen = [];
  const fetchImpl = async (url, init) => { seen.push(init.headers); return { status: 201, json: async () => ({}) }; };
  const details = { name: 'N', email: 'e@example.test', password: 'Valid-pass-1', role: 'spm_leaver' };
  // Emulator (no App Check) and the legacy no-argument call: sent without a token.
  assert.equal((await register('http://localhost:8000', details, fetchImpl)).ok, true);
  assert.equal((await register('http://localhost:8000', details, fetchImpl, { required: false, getToken: null })).ok, true);
  // Staging: the token is attached.
  assert.equal((await register('http://localhost:8000', details, fetchImpl,
    { required: true, getToken: async () => 'app-check-token' })).ok, true);
  assert.equal(seen.length, 3);
  assert.equal(seen[0][APP_CHECK_HEADER], undefined);
  assert.equal(seen[1][APP_CHECK_HEADER], undefined);
  assert.equal(seen[2][APP_CHECK_HEADER], 'app-check-token');
  // Required but unobtainable (provider down, not configured, empty token): fail closed, nothing is sent.
  for (const getToken of [async () => { throw new Error('provider down'); }, null, async () => '']) {
    const result = await register('http://localhost:8000', details, fetchImpl, { required: true, getToken });
    assert.deepEqual(result, { ok: false, message: M.protectionUnavailable });
  }
  assert.equal(seen.length, 3, 'no request without a required token');
  // An invalid password is refused before any token is requested.
  let asked = false;
  await register('', { ...details, password: '1' }, fetchImpl, { required: true, getToken: async () => { asked = true; return 't'; } });
  assert.equal(asked, false);
  assert.deepEqual(await appCheckHeaders(null), {});
});
