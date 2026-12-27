// frontend/src/utils/localProduction.test.js — node --test src/utils/localProduction.test.js
//
// M6-4 P0A: LOCAL PRODUCTION (Vite dev server only, real production Firebase, backend on a loopback address) and the
// closed production registration. Synthetic configuration values only; no Firebase, no network.
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { resolveApiBaseUrl } from './apiBaseUrl.js';
import { selectBrowserEnvironment } from './browserEnvironment.js';
import {
  FirebaseEnvironmentError, LOCAL_PRODUCTION_VARIABLE, isLocalProduction, resolveFirebaseEnvironment,
} from './firebaseEnvironment.js';
import {
  REGISTRATION_PLANS, capabilitiesFor, registrationPlan, shouldProbeAccountAccess,
} from './environmentCapabilities.js';

const PRODUCTION_CONFIG = Object.freeze({
  VITE_FIREBASE_API_KEY: 'synthetic-production-api-key',
  VITE_FIREBASE_AUTH_DOMAIN: 'route2unikl.firebaseapp.com',
  VITE_FIREBASE_PROJECT_ID: 'route2unikl',
  VITE_FIREBASE_STORAGE_BUCKET: 'route2unikl.firebasestorage.app',
  VITE_FIREBASE_MESSAGING_SENDER_ID: '200000000002',
  VITE_FIREBASE_APP_ID: '1:200000000002:web:fedcba9876543210',
});
const local = (api = 'http://127.0.0.1:8002', extra = {}) => ({
  VITE_ROUTE2UNIKL_ENV: 'production', VITE_ROUTE2UNIKL_API_BASE_URL: api, [LOCAL_PRODUCTION_VARIABLE]: 'true',
  ...PRODUCTION_CONFIG, DEV: true, ...extra,
});
const refused = (fn) => assert.throws(fn, FirebaseEnvironmentError);

describe('local production: dev server only, loopback backend only', () => {
  test('a valid local production configuration resolves to production with a loopback API address', () => {
    const env = local();
    assert.equal(isLocalProduction(env), true);
    assert.equal(resolveFirebaseEnvironment(env).environment, 'production');
    assert.equal(resolveApiBaseUrl(env), 'http://127.0.0.1:8002');
    assert.equal(resolveApiBaseUrl(local('http://localhost:8002')), 'http://localhost:8002');
  });

  test('never in a build or hosted site, and only the exact value true', () => {
    refused(() => resolveFirebaseEnvironment(local(undefined, { DEV: false })));
    assert.equal(isLocalProduction(local(undefined, { DEV: false })), false);
    for (const value of ['TRUE', '1', 'yes', '']) {
      refused(() => resolveFirebaseEnvironment(local(undefined, { [LOCAL_PRODUCTION_VARIABLE]: value })));
    }
    const build = selectBrowserEnvironment({ ...local(), DEV: undefined }, { dev: false });
    assert.match(build.error, new RegExp(`${LOCAL_PRODUCTION_VARIABLE} is available only in the Vite dev server`));
  });

  test('the API address must be loopback with a port (no LAN, public, wildcard or portless address)', () => {
    for (const api of ['http://192.168.1.20:8002', 'http://10.0.0.5:8002', 'http://0.0.0.0:8002', 'http://localhost',
      'http://api.example.edu.my:8002', 'https://api.example.edu.my', 'http://*.localhost:8002', 'http://127.0.0.1:8002/x']) {
      refused(() => resolveApiBaseUrl(local(api)));
    }
  });

  test('without the flag, production still requires an https public backend', () => {
    const plain = { VITE_ROUTE2UNIKL_ENV: 'production', VITE_ROUTE2UNIKL_API_BASE_URL: 'http://127.0.0.1:8002', ...PRODUCTION_CONFIG, DEV: true };
    assert.equal(isLocalProduction(plain), false);
    refused(() => resolveApiBaseUrl(plain));
    assert.equal(resolveApiBaseUrl({ ...plain, VITE_ROUTE2UNIKL_API_BASE_URL: 'https://api.example.edu.my' }), 'https://api.example.edu.my');
  });

  test('emulator and staging modes refuse the local-production variable', () => {
    refused(() => resolveFirebaseEnvironment({ VITE_ROUTE2UNIKL_ENV: 'emulator', [LOCAL_PRODUCTION_VARIABLE]: 'true', DEV: true }));
    const staging = {
      VITE_ROUTE2UNIKL_ENV: 'staging', VITE_ROUTE2UNIKL_STAGING_PROJECT_ID: 'r2u-staging-test',
      VITE_STAGING_FIREBASE_API_KEY: 'synthetic-staging-api-key', VITE_STAGING_FIREBASE_AUTH_DOMAIN: 'r2u-staging-test.firebaseapp.com',
      VITE_STAGING_FIREBASE_PROJECT_ID: 'r2u-staging-test', VITE_STAGING_FIREBASE_STORAGE_BUCKET: 'r2u-staging-test.firebasestorage.app',
      VITE_STAGING_FIREBASE_MESSAGING_SENDER_ID: '100000000001', VITE_STAGING_FIREBASE_APP_ID: '1:100000000001:web:0123456789abcdef',
      [LOCAL_PRODUCTION_VARIABLE]: 'true', DEV: true,
    };
    refused(() => resolveFirebaseEnvironment(staging));
  });

  test('the production browser selection carries the flag, and nothing from staging', () => {
    const selection = selectBrowserEnvironment({ ...local(), DEV: undefined }, { dev: true });
    assert.equal(selection.error, null);
    assert.equal(selection.variables[LOCAL_PRODUCTION_VARIABLE], 'true');
    assert.ok(!Object.keys(selection.variables).some((name) => name.startsWith('VITE_STAGING_')));
  });
});

describe('production registration is closed (M6-4 P0A)', () => {
  test('no registration plan; existing-account sign-in keeps the access probe for students, never administrators', () => {
    const production = capabilitiesFor('production');
    assert.equal(registrationPlan(production), REGISTRATION_PLANS.unavailable);
    assert.equal(production.browserRegistration, false);
    assert.equal(production.backendRegistration, false);
    assert.equal(shouldProbeAccountAccess(production, false), true);
    assert.equal(shouldProbeAccountAccess(production, true), false);
  });

  test('the login page shows the registration link only when a registration path exists', () => {
    const login = readFileSync(new URL('../pages/auth/Login.jsx', import.meta.url), 'utf8');
    assert.match(login, /const REGISTRATION_OFFERED = registrationPlan\(capabilities\) !== REGISTRATION_PLANS\.unavailable;/);
    assert.match(login, /\{REGISTRATION_OFFERED \? \(/);
    assert.equal((login.match(/to="\/register"/g) || []).length, 1, 'one link, inside the REGISTRATION_OFFERED branch');
    const linkAt = login.indexOf('to="/register"');
    assert.ok(linkAt > login.indexOf('{REGISTRATION_OFFERED ? (') && linkAt < login.indexOf(') : ('));
  });

  test('the landing page leads to registration only when a registration path exists, otherwise to sign-in', () => {
    const landing = readFileSync(new URL('../pages/LandingPage.jsx', import.meta.url), 'utf8');
    assert.match(landing, /const REGISTRATION_OFFERED = registrationPlan\(capabilities\) !== REGISTRATION_PLANS\.unavailable;/);
    assert.equal((landing.match(/'\/register'/g) || []).length, 1, 'one registration target, inside the REGISTRATION_OFFERED choice');
    assert.match(landing, /navigate\(REGISTRATION_OFFERED \? '\/register' : '\/login'\)/);
    assert.ok(!/to="\/register"/.test(landing), 'no unconditional registration link');
  });

  test('a direct visit to /register is refused by the page itself (submit disabled, notice shown, no call made)', () => {
    const register = readFileSync(new URL('../pages/auth/Register.jsx', import.meta.url), 'utf8');
    assert.match(register, /const REGISTRATION_UNAVAILABLE = REGISTRATION_PLAN === REGISTRATION_PLANS\.unavailable;/);
    assert.match(register, /if \(REGISTRATION_UNAVAILABLE\) \{\s*setError\(REGISTRATION_UNAVAILABLE_MESSAGE\);/);
    assert.match(register, /disabled=\{REGISTRATION_UNAVAILABLE\}/);
  });
});
