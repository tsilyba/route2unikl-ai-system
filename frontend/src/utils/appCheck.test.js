// frontend/src/utils/appCheck.test.js — node --test src/utils/appCheck.test.js
//
// M6-3D: App Check for the protected backend requests. Mocked SDK only (no browser, Firebase, reCAPTCHA or network).
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  APP_CHECK_HEADER, AppCheckUnavailableError, appCheckSettings, createAppCheckTokenSource, protectedRequestHeaders,
} from './appCheck.js';
import { STAGING_APP_CHECK_SITE_KEY_VARIABLE } from './firebaseEnvironment.js';

const SITE_KEY = 'synthetic-site-key-0123456789abcdefghij';

const mockSdk = ({ failInit = false, failToken = false, token = 'app-check-token' } = {}) => {
  const calls = { load: 0, init: [], token: 0, providers: [] };
  class ReCaptchaEnterpriseProvider {
    constructor(key) { calls.providers.push(key); this.key = key; }
  }
  const sdk = {
    ReCaptchaEnterpriseProvider,
    initializeAppCheck: (app, options) => {
      if (failInit) throw new Error('reCAPTCHA script failed');
      calls.init.push({ app, options });
      return { instance: true };
    },
    getToken: async (instance, forceRefresh) => {
      calls.token += 1;
      assert.equal(forceRefresh, false);
      if (failToken) throw new Error('attestation failed: secret detail');
      return { token };
    },
  };
  return { calls, loadSdk: async () => { calls.load += 1; return sdk; } };
};

describe('appCheckSettings: required outside the emulator; the key is staging-only', () => {
  test('per environment', () => {
    assert.deepEqual(appCheckSettings({}, 'emulator'), { required: false, siteKey: null, debugToken: null });
    assert.deepEqual(appCheckSettings({ [STAGING_APP_CHECK_SITE_KEY_VARIABLE]: SITE_KEY }, 'staging'),
      { required: true, siteKey: SITE_KEY, debugToken: null });
    assert.deepEqual(appCheckSettings({}, 'staging'), { required: true, siteKey: null, debugToken: null });
    assert.deepEqual(appCheckSettings({ [STAGING_APP_CHECK_SITE_KEY_VARIABLE]: 'bad key!' }, 'staging'),
      { required: true, siteKey: null, debugToken: null });
    // Production never reads the staging key (it is refused there anyway) and has none yet: fail closed.
    assert.deepEqual(appCheckSettings({ [STAGING_APP_CHECK_SITE_KEY_VARIABLE]: SITE_KEY }, 'production'),
      { required: true, siteKey: null, debugToken: null });
    assert.deepEqual(appCheckSettings({}, null), { required: true, siteKey: null, debugToken: null });
  });
});

describe('createAppCheckTokenSource: lazy reCAPTCHA Enterprise, no auto-refresh, fixed error words', () => {
  const app = { name: '[DEFAULT]' };

  test('no source in the emulator (no App Check code runs)', () => {
    assert.equal(createAppCheckTokenSource(appCheckSettings({}, 'emulator'), mockSdk()), null);
  });

  test('nothing is loaded before the first protected request; then initialised once', async () => {
    const { calls, loadSdk } = mockSdk();
    const getToken = createAppCheckTokenSource({ required: true, siteKey: SITE_KEY }, { currentApp: () => app, loadSdk });
    assert.equal(calls.load, 0, 'the SDK (and the reCAPTCHA script) is not loaded until needed');
    assert.equal(await getToken(), 'app-check-token');
    assert.equal(await getToken(), 'app-check-token');
    assert.equal(calls.init.length, 1);
    assert.equal(calls.init[0].app, app);
    assert.equal(calls.init[0].options.isTokenAutoRefreshEnabled, false);
    assert.deepEqual(calls.providers, [SITE_KEY]);
    assert.equal(calls.token, 2);
  });

  test('missing key, missing app or SDK failures reject with fixed words, never the SDK message', async () => {
    const cases = [
      [{ required: true, siteKey: null }, () => app, mockSdk()],
      [{ required: true, siteKey: SITE_KEY }, () => null, mockSdk()],
      [{ required: true, siteKey: SITE_KEY }, () => app, mockSdk({ failInit: true })],
      [{ required: true, siteKey: SITE_KEY }, () => app, mockSdk({ failToken: true })],
      [{ required: true, siteKey: SITE_KEY }, () => app, mockSdk({ token: '' })],
    ];
    for (const [settings, currentApp, { loadSdk }] of cases) {
      const getToken = createAppCheckTokenSource(settings, { currentApp, loadSdk });
      await assert.rejects(getToken(), (error) => error instanceof AppCheckUnavailableError
        && !error.message.includes('secret detail'));
    }
  });

  test('protectedRequestHeaders: {} when not required, the header when obtained, null when unobtainable', async () => {
    assert.deepEqual(await protectedRequestHeaders(null), {});
    assert.deepEqual(await protectedRequestHeaders({ required: false, getToken: null }), {});
    assert.deepEqual(await protectedRequestHeaders({ required: true, getToken: async () => 't' }), { [APP_CHECK_HEADER]: 't' });
    assert.equal(await protectedRequestHeaders({ required: true, getToken: null }), null);
    assert.equal(await protectedRequestHeaders({ required: true, getToken: async () => { throw new Error('x'); } }), null);
  });
});

describe('source: App Check is lazy and never in debug mode', () => {
  const src = join(fileURLToPath(new URL('.', import.meta.url)), '..');
  const files = [];
  const walk = (dir) => {
    for (const entry of readdirSync(dir)) {
      const path = join(dir, entry);
      if (statSync(path).isDirectory()) walk(path);
      else if (/\.(js|jsx)$/.test(entry) && !entry.endsWith('.test.js')) files.push(path);
    }
  };
  walk(src);

  test('no debug token or debug provider anywhere; firebase/app-check only in appCheckClient.js, used lazily', () => {
    for (const file of files) {
      const text = readFileSync(file, 'utf8');
      assert.doesNotMatch(text, /ReCaptchaV3Provider|CustomProvider/, file);
      if (!file.endsWith(join('utils', 'appCheck.js'))) assert.doesNotMatch(text, /FIREBASE_APPCHECK_DEBUG_TOKEN/, file);
      if (!file.endsWith('appCheckClient.js')) assert.doesNotMatch(text, /firebase\/app-check/, file);
    }
    const client = readFileSync(join(src, 'appCheckClient.js'), 'utf8');
    assert.match(client, /import \{ ReCaptchaEnterpriseProvider, getToken, initializeAppCheck \} from 'firebase\/app-check';/);
    // Initialisation (and so the reCAPTCHA script) happens only inside the token source, on the first protected request.
    assert.doesNotMatch(client, /initializeAppCheck\s*\(/, 'never called at module load');
    assert.doesNotMatch(readFileSync(join(src, 'firebase.js'), 'utf8'), /app-check|appCheck/, 'firebase.js is unchanged');
  });

  test('both protected requests pass the App Check object', () => {
    assert.match(readFileSync(join(src, 'pages', 'auth', 'Register.jsx'), 'utf8'),
      /registerThroughBackend\(API_BASE_URL, form, undefined, appCheck\)/);
    assert.match(readFileSync(join(src, 'pages', 'user', 'CompleteProfile.jsx'), 'utf8'),
      /completeProfile\(authFetch, \{ name, role \}, appCheck\)/);
  });
});

describe('local staging (M6-3F): the debug token is used only in the dev server against staging', () => {
  const TOKEN = '0f1e2d3c-4b5a-4987-a654-3210fedcba98';
  const local = { VITE_ROUTE2UNIKL_ENV: 'staging', VITE_ROUTE2UNIKL_LOCAL_STAGING: 'true', DEV: true,
    [STAGING_APP_CHECK_SITE_KEY_VARIABLE]: SITE_KEY, VITE_LOCAL_STAGING_APP_CHECK_DEBUG_TOKEN: TOKEN };

  test('settings carry the token only for local staging in the dev server', () => {
    assert.deepEqual(appCheckSettings(local, 'staging'), { required: true, siteKey: SITE_KEY, debugToken: TOKEN });
    assert.equal(appCheckSettings({ ...local, DEV: false }, 'staging').debugToken, null, 'never in a build');
    assert.equal(appCheckSettings({ ...local, VITE_ROUTE2UNIKL_LOCAL_STAGING: undefined }, 'staging').debugToken, null);
    assert.equal(appCheckSettings({ ...local, VITE_LOCAL_STAGING_APP_CHECK_DEBUG_TOKEN: 'not-a-uuid' }, 'staging').debugToken, null);
    assert.equal(appCheckSettings(local, 'production').debugToken, null);
    assert.equal(appCheckSettings(local, 'emulator').required, false);
  });

  test('the SDK reads the token from the global only when configured; otherwise it is never set', async () => {
    delete globalThis.FIREBASE_APPCHECK_DEBUG_TOKEN;
    const app = { name: '[DEFAULT]' };
    const plain = mockSdk();
    await createAppCheckTokenSource({ required: true, siteKey: SITE_KEY, debugToken: null },
      { currentApp: () => app, loadSdk: plain.loadSdk })();
    assert.equal(globalThis.FIREBASE_APPCHECK_DEBUG_TOKEN, undefined);
    const debug = mockSdk();
    assert.equal(await createAppCheckTokenSource(appCheckSettings(local, 'staging'),
      { currentApp: () => app, loadSdk: debug.loadSdk })(), 'app-check-token');
    assert.equal(globalThis.FIREBASE_APPCHECK_DEBUG_TOKEN, TOKEN);
    delete globalThis.FIREBASE_APPCHECK_DEBUG_TOKEN;
  });
});
