// frontend/src/utils/firebaseEnvironment.test.js
//
// Explicit frontend Firebase environment (M3D-0B.1): VITE_ROUTE2UNIKL_ENV is required, each mode
// accepts only its own configuration, and Firebase is never initialised after a validation failure.
// Synthetic values and a recording mock of the Firebase SDK only: no browser, Firebase or network.
// Run from the frontend folder:
//   node --test src/utils/firebaseEnvironment.test.js
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { emulatorFirebaseConfig } from './firebaseEmulator.js';
import {
  CONFIGURATION_FAILURE,
  ENVIRONMENT_VARIABLE_NAMES,
  FirebaseEnvironmentError,
  FirebaseInitializationError,
  INITIALIZATION_FAILED_MESSAGE,
  INITIALIZATION_FAILURE,
  LEGACY_EMULATOR_FLAG,
  PRODUCTION_CONFIG_VARIABLES,
  STAGING_CONFIG_VARIABLES,
  STAGING_ONLY_VARIABLES,
  STAGING_PROJECT_VARIABLE,
  firebaseModuleExports,
  initializeFirebaseClients,
  resolveFirebaseEnvironment,
} from './firebaseEnvironment.js';

// ---------------------------------------------------------------------------------------------
// Synthetic configuration (never real values). Production keeps the real project ID because
// production mode requires it; every other production value is a placeholder.
// ---------------------------------------------------------------------------------------------
const PRODUCTION_VALUES = Object.freeze({
  VITE_FIREBASE_API_KEY: 'synthetic-production-api-key',
  VITE_FIREBASE_AUTH_DOMAIN: 'route2unikl.firebaseapp.com',
  VITE_FIREBASE_PROJECT_ID: 'route2unikl',
  VITE_FIREBASE_STORAGE_BUCKET: 'route2unikl.firebasestorage.app',
  VITE_FIREBASE_MESSAGING_SENDER_ID: '200000000002',
  VITE_FIREBASE_APP_ID: '1:200000000002:web:fedcba9876543210',
});

const STAGING_ID = 'r2u-synthetic-staging';
const STAGING_VALUES = Object.freeze({
  VITE_STAGING_FIREBASE_API_KEY: 'synthetic-staging-api-key',
  VITE_STAGING_FIREBASE_AUTH_DOMAIN: `${STAGING_ID}.firebaseapp.com`,
  VITE_STAGING_FIREBASE_PROJECT_ID: STAGING_ID,
  VITE_STAGING_FIREBASE_STORAGE_BUCKET: `${STAGING_ID}.firebasestorage.app`,
  VITE_STAGING_FIREBASE_MESSAGING_SENDER_ID: '100000000001',
  VITE_STAGING_FIREBASE_APP_ID: '1:100000000001:web:0123456789abcdef',
});

// `.env` is loaded in every Vite mode, so the production values are present in all of these.
const emulatorEnv = (extra = {}) => ({ DEV: true, VITE_ROUTE2UNIKL_ENV: 'emulator', ...PRODUCTION_VALUES, ...extra });
const stagingEnv = (extra = {}) => ({
  DEV: true,
  VITE_ROUTE2UNIKL_ENV: 'staging',
  ...PRODUCTION_VALUES,
  [STAGING_PROJECT_VARIABLE]: STAGING_ID,
  ...STAGING_VALUES,
  ...extra,
});
const productionEnv = (extra = {}) => ({ DEV: false, VITE_ROUTE2UNIKL_ENV: 'production', ...PRODUCTION_VALUES, ...extra });

const without = (env, ...names) => {
  const copy = { ...env };
  for (const name of names) delete copy[name];
  return copy;
};

const configFrom = (values, variables) =>
  Object.fromEntries(Object.entries(variables).map(([field, name]) => [field, values[name]]));

// Text a real SDK error might carry; it must never reach a message, a cause or the module exports.
const SDK_ERROR_TEXT = 'SYNTHETIC-SDK-DETAIL apiKey=synthetic-production-api-key projectId=r2u-leak-check';

// A Firebase SDK stand-in that records every call in order. Options make one step throw
// (`failAt`), return nothing (`emptyFrom`), or make deleteApp throw or reject (`deleteAppFails`).
const mockSdk = ({ initializedProjectId, failAt, emptyFrom, deleteAppFails } = {}) => {
  const calls = [];
  const authClient = { kind: 'mock-auth' };
  const dbClient = { kind: 'mock-firestore' };
  const step = (name, record, value) => {
    calls.push(record);
    if (failAt === name) {
      const error = new Error(SDK_ERROR_TEXT);
      error.code = 'synthetic/sdk-failure';
      throw error;
    }
    return emptyFrom === name ? undefined : value;
  };
  const sdk = {
    initializeApp: (config) => step('initializeApp', ['initializeApp', config],
      { options: { ...config, ...(initializedProjectId ? { projectId: initializedProjectId } : {}) } }),
    deleteApp: (app) => {
      calls.push(['deleteApp', app.options.projectId]);
      if (deleteAppFails === 'throw') throw new Error(SDK_ERROR_TEXT);
      return deleteAppFails === 'reject' ? Promise.reject(new Error(SDK_ERROR_TEXT)) : Promise.resolve();
    },
    getAuth: (app) => step('getAuth', ['getAuth', app.options.projectId], authClient),
    getFirestore: (app) => step('getFirestore', ['getFirestore', app.options.projectId], dbClient),
    connectAuthEmulator: (auth, url) => step('connectAuthEmulator', ['connectAuthEmulator', auth, url]),
    connectFirestoreEmulator: (db, host, port) =>
      step('connectFirestoreEmulator', ['connectFirestoreEmulator', db, host, port]),
  };
  return { sdk, calls, authClient, dbClient };
};

// Configuration values that must never appear in an error message.
const configValues = (env) =>
  Object.entries(env !== null && typeof env === 'object' ? env : {})
    .filter(([name, value]) => /FIREBASE|STAGING_PROJECT/.test(name) && typeof value === 'string')
    .map(([, value]) => value.trim())
    .filter((value) => value.length >= 6 && value !== 'route2unikl');

const assertRefused = (env, messagePattern) => {
  assert.throws(
    () => resolveFirebaseEnvironment(env),
    (error) => error instanceof FirebaseEnvironmentError && messagePattern.test(error.message),
  );
  const { sdk, calls } = mockSdk();
  const result = initializeFirebaseClients(env, sdk);
  assert.equal(result.ok, false);
  assert.ok(result.error instanceof FirebaseEnvironmentError);
  assert.match(result.error.message, messagePattern);
  assert.equal(result.app, null);
  assert.equal(result.auth, null);
  assert.equal(result.db, null);
  assert.equal(result.environment, null);
  assert.equal(result.useEmulators, false);
  assert.deepEqual(calls, [], 'the Firebase SDK must not be called after a validation failure');
  for (const value of configValues(env)) {
    assert.ok(!result.error.message.includes(value), `the message must not contain a configuration value: ${result.error.message}`);
  }
};

// ---------------------------------------------------------------------------------------------
describe('explicit environment selector (VITE_ROUTE2UNIKL_ENV)', () => {
  test('missing selector is refused, never defaulting to production', () => {
    assertRefused(without(productionEnv(), 'VITE_ROUTE2UNIKL_ENV'), /must be set explicitly/);
    assertRefused(productionEnv({ VITE_ROUTE2UNIKL_ENV: undefined }), /must be set explicitly/);
  });

  test('empty selector is refused', () => {
    assertRefused(productionEnv({ VITE_ROUTE2UNIKL_ENV: '' }), /must be set explicitly/);
  });

  test('malformed selector is refused, without trimming or case-folding', () => {
    const malformed = ['Emulator', 'EMULATOR', ' emulator', 'emulator ', 'Staging', 'staging\n', 'Production',
      'PRODUCTION', ' production', 'production\t', 'prod', 'dev', 'development', 'test', 'true', '1',
      'emulator,production', 'demo-route2unikl', 'route2unikl', true, 1, null, {}];
    for (const value of malformed) {
      for (const base of [emulatorEnv, stagingEnv, productionEnv]) {
        assertRefused(base({ VITE_ROUTE2UNIKL_ENV: value }), /must be exactly 'emulator', 'staging' or 'production'/);
      }
    }
  });

  test('an unavailable environment object is refused', () => {
    for (const env of [undefined, null, 'production', 42]) {
      assertRefused(env, /environment is unavailable/);
    }
  });

  test('the pre-M3D-0B.1 commands without the selector now fail closed', () => {
    // Old emulator command: only the legacy flag in the dev server.
    assertRefused(without(emulatorEnv({ [LEGACY_EMULATOR_FLAG]: 'true' }), 'VITE_ROUTE2UNIKL_ENV'), /must be set explicitly/);
    // Old production dev server or build: only .env.
    assertRefused({ DEV: true, ...PRODUCTION_VALUES }, /must be set explicitly/);
    assertRefused({ DEV: false, ...PRODUCTION_VALUES }, /must be set explicitly/);
  });
});

// ---------------------------------------------------------------------------------------------
describe('emulator mode', () => {
  test('valid in the dev server: demo project, no production value', () => {
    const environment = resolveFirebaseEnvironment(emulatorEnv());
    assert.equal(environment.environment, 'emulator');
    assert.equal(environment.useEmulators, true);
    assert.equal(environment.projectId, 'demo-route2unikl');
    assert.deepEqual(environment.config, emulatorFirebaseConfig());
    for (const value of Object.values(environment.config)) {
      assert.ok(!Object.values(PRODUCTION_VALUES).includes(value), value);
    }
    assert.deepEqual(environment.emulators, { authUrl: 'http://127.0.0.1:9099', firestoreHost: '127.0.0.1', firestorePort: 8080 });
    assert.ok(Object.isFrozen(environment));
    assert.ok(Object.isFrozen(environment.config));
  });

  test('the legacy flag set to exactly "true" is still accepted alongside the selector', () => {
    const environment = resolveFirebaseEnvironment(emulatorEnv({ [LEGACY_EMULATOR_FLAG]: 'true' }));
    assert.equal(environment.environment, 'emulator');
    assert.deepEqual(environment.config, emulatorFirebaseConfig());
  });

  test('works without any production value present', () => {
    const env = without(emulatorEnv(), ...Object.values(PRODUCTION_CONFIG_VARIABLES));
    assert.deepEqual(resolveFirebaseEnvironment(env).config, emulatorFirebaseConfig());
  });

  test('a build never uses the emulators and never falls back to another project', () => {
    for (const dev of [false, undefined, 'true', 1]) {
      assertRefused(emulatorEnv({ DEV: dev }), /only in the Vite dev server/);
      assertRefused(emulatorEnv({ DEV: dev, [LEGACY_EMULATOR_FLAG]: 'true' }), /only in the Vite dev server/);
    }
  });

  test('a contradictory legacy emulator flag is refused', () => {
    for (const flag of ['false', 'TRUE', 'True', '1', 'yes', ' true', 'true ', '', true]) {
      assertRefused(emulatorEnv({ [LEGACY_EMULATOR_FLAG]: flag }), /contradicts VITE_ROUTE2UNIKL_ENV=emulator/);
    }
  });

  test('staging variables are refused in emulator mode', () => {
    for (const name of STAGING_ONLY_VARIABLES) {
      assertRefused(emulatorEnv({ [name]: stagingEnv()[name] }), /must not be set in emulator mode/);
    }
  });

  test('initialisation is unchanged: demo app, then both clients connected to the loopback emulators', () => {
    const { sdk, calls, authClient, dbClient } = mockSdk();
    const result = initializeFirebaseClients(emulatorEnv({ [LEGACY_EMULATOR_FLAG]: 'true' }), sdk);
    assert.equal(result.ok, true);
    assert.equal(result.error, null);
    assert.equal(result.useEmulators, true);
    assert.equal(result.auth, authClient);
    assert.equal(result.db, dbClient);
    assert.deepEqual(calls, [
      ['initializeApp', {
        apiKey: 'demo-api-key',
        authDomain: 'demo-route2unikl.firebaseapp.com',
        projectId: 'demo-route2unikl',
        appId: 'demo-app-id',
      }],
      ['getAuth', 'demo-route2unikl'],
      ['getFirestore', 'demo-route2unikl'],
      ['connectAuthEmulator', authClient, 'http://127.0.0.1:9099'],
      ['connectFirestoreEmulator', dbClient, '127.0.0.1', 8080],
    ]);
  });
});

// ---------------------------------------------------------------------------------------------
describe('staging mode', () => {
  const expectedStagingConfig = configFrom(STAGING_VALUES, STAGING_CONFIG_VARIABLES);

  test('valid with synthetic configuration, ignoring the inherited production values', () => {
    for (const dev of [true, false]) {
      const environment = resolveFirebaseEnvironment(stagingEnv({ DEV: dev }));
      assert.equal(environment.environment, 'staging');
      assert.equal(environment.useEmulators, false);
      assert.equal(environment.projectId, STAGING_ID);
      assert.equal(environment.emulators, null);
      assert.deepEqual(environment.config, expectedStagingConfig);
      for (const value of Object.values(environment.config)) {
        assert.ok(!Object.values(PRODUCTION_VALUES).includes(value), value);
      }
    }
  });

  test('valid without any production value present', () => {
    const env = without(stagingEnv(), ...Object.values(PRODUCTION_CONFIG_VARIABLES));
    assert.deepEqual(resolveFirebaseEnvironment(env).config, expectedStagingConfig);
  });

  test('accepts the alternative default domain and bucket of the same project', () => {
    const env = stagingEnv({
      VITE_STAGING_FIREBASE_AUTH_DOMAIN: `${STAGING_ID}.web.app`,
      VITE_STAGING_FIREBASE_STORAGE_BUCKET: `${STAGING_ID}.appspot.com`,
    });
    assert.equal(resolveFirebaseEnvironment(env).projectId, STAGING_ID);
  });

  test('initialises the staging project only, with no emulator connection', () => {
    const { sdk, calls } = mockSdk();
    const result = initializeFirebaseClients(stagingEnv(), sdk);
    assert.equal(result.ok, true);
    assert.equal(result.useEmulators, false);
    assert.deepEqual(calls, [
      ['initializeApp', expectedStagingConfig],
      ['getAuth', STAGING_ID],
      ['getFirestore', STAGING_ID],
    ]);
  });

  test('targeting the production project route2unikl is refused', () => {
    assertRefused(stagingEnv({ [STAGING_PROJECT_VARIABLE]: 'route2unikl' }), /VITE_ROUTE2UNIKL_STAGING_PROJECT_ID must not be the production project/);
    assertRefused(stagingEnv({ VITE_STAGING_FIREBASE_PROJECT_ID: 'route2unikl' }), /VITE_STAGING_FIREBASE_PROJECT_ID must not be the production project/);
    // Fully consistent production values under the staging names are still refused.
    assertRefused(stagingEnv({
      [STAGING_PROJECT_VARIABLE]: 'route2unikl',
      ...Object.fromEntries(Object.entries(STAGING_CONFIG_VARIABLES)
        .map(([field, name]) => [name, PRODUCTION_VALUES[PRODUCTION_CONFIG_VARIABLES[field]]])),
    }), /must not be the production project/);
  });

  test('targeting a demo- project is refused', () => {
    assertRefused(stagingEnv({ [STAGING_PROJECT_VARIABLE]: 'demo-route2unikl' }), /must not be a demo- \(emulator\) project/);
    assertRefused(stagingEnv({ VITE_STAGING_FIREBASE_PROJECT_ID: 'demo-staging' }), /must not be a demo- \(emulator\) project/);
  });

  test('an invalid staging project ID is refused', () => {
    for (const id of ['R2U-Staging', 'abc', 'r2u_staging', 'r2u-synthetic-staging-', '1r2u-staging', 'r2u.staging']) {
      assertRefused(stagingEnv({ [STAGING_PROJECT_VARIABLE]: id }), /not a valid Firebase project ID/);
    }
    assertRefused(stagingEnv({ [STAGING_PROJECT_VARIABLE]: ` ${STAGING_ID}` }), /must not start or end with whitespace/);
  });

  test('missing staging configuration is refused, never filled from production', () => {
    for (const name of STAGING_ONLY_VARIABLES) {
      assertRefused(without(stagingEnv(), name), new RegExp(`${name} must be set for staging mode`));
      assertRefused(stagingEnv({ [name]: '' }), new RegExp(`${name} must be set for staging mode`));
      assertRefused(stagingEnv({ [name]: `${stagingEnv()[name]} ` }), new RegExp(`${name} must not start or end with whitespace`));
    }
  });

  test('a .env.staging that uses the production variable names is refused', () => {
    // Staging values written under VITE_FIREBASE_* instead of VITE_STAGING_FIREBASE_*.
    const env = {
      DEV: true,
      VITE_ROUTE2UNIKL_ENV: 'staging',
      [STAGING_PROJECT_VARIABLE]: STAGING_ID,
      ...Object.fromEntries(Object.entries(PRODUCTION_CONFIG_VARIABLES)
        .map(([field, name]) => [name, STAGING_VALUES[STAGING_CONFIG_VARIABLES[field]]])),
    };
    assertRefused(env, /VITE_STAGING_FIREBASE_API_KEY must be set for staging mode/);
  });

  test('mixed staging and production configuration is refused', () => {
    for (const [field, stagingName] of Object.entries(STAGING_CONFIG_VARIABLES)) {
      const productionValue = PRODUCTION_VALUES[PRODUCTION_CONFIG_VARIABLES[field]];
      assertRefused(stagingEnv({ [stagingName]: productionValue }), /./);
    }
    assertRefused(stagingEnv({ VITE_STAGING_FIREBASE_API_KEY: PRODUCTION_VALUES.VITE_FIREBASE_API_KEY }),
      /VITE_STAGING_FIREBASE_API_KEY repeats a production configuration value/);
    assertRefused(stagingEnv({ VITE_STAGING_FIREBASE_AUTH_DOMAIN: PRODUCTION_VALUES.VITE_FIREBASE_AUTH_DOMAIN }), /own domain/);
    assertRefused(stagingEnv({ VITE_STAGING_FIREBASE_STORAGE_BUCKET: PRODUCTION_VALUES.VITE_FIREBASE_STORAGE_BUCKET }), /own bucket/);
    assertRefused(stagingEnv({
      VITE_STAGING_FIREBASE_MESSAGING_SENDER_ID: PRODUCTION_VALUES.VITE_FIREBASE_MESSAGING_SENDER_ID,
      VITE_STAGING_FIREBASE_APP_ID: PRODUCTION_VALUES.VITE_FIREBASE_APP_ID,
    }), /repeats a production configuration value/);
    // A staging value equal to a production value of another field is refused as well.
    assertRefused(stagingEnv({ VITE_STAGING_FIREBASE_API_KEY: PRODUCTION_VALUES.VITE_FIREBASE_APP_ID }), /repeats a production configuration value/);
  });

  test('the effective configuration must target the intended staging project', () => {
    assertRefused(stagingEnv({ VITE_STAGING_FIREBASE_PROJECT_ID: 'r2u-other-staging' }), /must equal VITE_ROUTE2UNIKL_STAGING_PROJECT_ID/);
    assertRefused(stagingEnv({ VITE_STAGING_FIREBASE_AUTH_DOMAIN: 'r2u-other-staging.firebaseapp.com' }), /own domain/);
    assertRefused(stagingEnv({ VITE_STAGING_FIREBASE_AUTH_DOMAIN: 'login.example.test' }), /own domain/);
    assertRefused(stagingEnv({ VITE_STAGING_FIREBASE_STORAGE_BUCKET: 'r2u-other-staging.appspot.com' }), /own bucket/);
    assertRefused(stagingEnv({ VITE_STAGING_FIREBASE_MESSAGING_SENDER_ID: 'abc' }), /project number/);
    assertRefused(stagingEnv({ VITE_STAGING_FIREBASE_APP_ID: '1:999999999999:web:0123456789abcdef' }), /web app ID of the same project/);
    assertRefused(stagingEnv({ VITE_STAGING_FIREBASE_APP_ID: '1:100000000001:android:0123456789abcdef' }), /web app ID/);
  });

  test('the legacy emulator flag is refused in staging mode', () => {
    for (const flag of ['true', 'false', '', 'TRUE']) {
      assertRefused(stagingEnv({ [LEGACY_EMULATOR_FLAG]: flag }), /contradicts VITE_ROUTE2UNIKL_ENV=staging/);
    }
  });
});

// ---------------------------------------------------------------------------------------------
describe('production mode', () => {
  const expectedProductionConfig = configFrom(PRODUCTION_VALUES, PRODUCTION_CONFIG_VARIABLES);

  test('valid with the expected project, in a build or in the dev server', () => {
    for (const dev of [false, true]) {
      const environment = resolveFirebaseEnvironment(productionEnv({ DEV: dev }));
      assert.equal(environment.environment, 'production');
      assert.equal(environment.useEmulators, false);
      assert.equal(environment.projectId, 'route2unikl');
      assert.equal(environment.emulators, null);
      assert.deepEqual(environment.config, expectedProductionConfig);
    }
  });

  test('initialises route2unikl only, with no emulator connection', () => {
    const { sdk, calls } = mockSdk();
    const result = initializeFirebaseClients(productionEnv(), sdk);
    assert.equal(result.ok, true);
    assert.equal(result.useEmulators, false);
    assert.deepEqual(calls, [
      ['initializeApp', expectedProductionConfig],
      ['getAuth', 'route2unikl'],
      ['getFirestore', 'route2unikl'],
    ]);
  });

  test('any project other than route2unikl is refused', () => {
    for (const id of ['route2unikl-staging', 'demo-route2unikl', STAGING_ID, 'Route2UniKL', 'route2unikl ', ' route2unikl']) {
      assertRefused(productionEnv({ VITE_FIREBASE_PROJECT_ID: id }),
        /VITE_FIREBASE_PROJECT_ID must (be the production project 'route2unikl'|not start or end with whitespace)/);
    }
  });

  test('a mixed or mismatched production configuration is refused (M6-2 completion)', () => {
    // Every value must belong to route2unikl: values copied from another project (staging, demo or any other) fail.
    assertRefused(productionEnv({ VITE_FIREBASE_AUTH_DOMAIN: 'r2u-staging-test.firebaseapp.com' }), /VITE_FIREBASE_AUTH_DOMAIN must be the production project's own domain/);
    assertRefused(productionEnv({ VITE_FIREBASE_AUTH_DOMAIN: 'demo-route2unikl.firebaseapp.com' }), /own domain/);
    assertRefused(productionEnv({ VITE_FIREBASE_STORAGE_BUCKET: 'r2u-staging-test.firebasestorage.app' }), /VITE_FIREBASE_STORAGE_BUCKET must be the production project's own bucket/);
    assertRefused(productionEnv({ VITE_FIREBASE_MESSAGING_SENDER_ID: 'route2unikl' }), /VITE_FIREBASE_MESSAGING_SENDER_ID must be the production project number/);
    assertRefused(productionEnv({ VITE_FIREBASE_APP_ID: '1:100000000001:web:0123456789abcdef' }), /VITE_FIREBASE_APP_ID must be a web app ID of the same project/);
    assertRefused(productionEnv({ VITE_FIREBASE_APP_ID: 'not-an-app-id' }), /VITE_FIREBASE_APP_ID/);
    for (const domain of ['route2unikl.firebaseapp.com', 'route2unikl.web.app']) {
      assert.equal(resolveFirebaseEnvironment(productionEnv({ VITE_FIREBASE_AUTH_DOMAIN: domain })).projectId, 'route2unikl');
    }
  });

  test('missing production configuration is refused', () => {
    for (const name of Object.values(PRODUCTION_CONFIG_VARIABLES)) {
      assertRefused(without(productionEnv(), name), new RegExp(`${name} must be set for production mode`));
      assertRefused(productionEnv({ [name]: '' }), new RegExp(`${name} must be set for production mode`));
    }
  });

  test('an emulator flag never turns production into an emulator or a production connection', () => {
    for (const dev of [true, false]) {
      for (const flag of ['true', 'false', '', 'TRUE']) {
        assertRefused(productionEnv({ DEV: dev, [LEGACY_EMULATOR_FLAG]: flag }), /contradicts VITE_ROUTE2UNIKL_ENV=production/);
      }
    }
  });

  test('staging variables are refused in production mode', () => {
    for (const name of STAGING_ONLY_VARIABLES) {
      assertRefused(productionEnv({ [name]: stagingEnv()[name] }), /must not be set in production mode/);
    }
  });
});

// ---------------------------------------------------------------------------------------------
describe('initializeFirebaseClients', () => {
  test('validation runs before the SDK: an invalid environment never reaches initializeApp', () => {
    const throwingSdk = new Proxy({}, {
      get: (_target, name) => () => assert.fail(`the Firebase SDK must not be called (${String(name)})`),
    });
    for (const env of [{}, productionEnv({ VITE_ROUTE2UNIKL_ENV: 'Production' }), emulatorEnv({ DEV: false }),
      stagingEnv({ [STAGING_PROJECT_VARIABLE]: 'route2unikl' }), productionEnv({ [LEGACY_EMULATOR_FLAG]: 'true' })]) {
      assert.equal(initializeFirebaseClients(env, throwingSdk).ok, false);
    }
  });

  test('an app initialised with a different project creates no Auth or Firestore client', () => {
    for (const [env, otherProject] of [[productionEnv(), 'r2u-other-project'], [stagingEnv(), 'route2unikl'], [emulatorEnv(), 'route2unikl']]) {
      const { sdk, calls } = mockSdk({ initializedProjectId: otherProject });
      const result = initializeFirebaseClients(env, sdk);
      assert.equal(result.ok, false);
      assert.equal(result.reason, INITIALIZATION_FAILURE);
      assert.ok(result.error instanceof FirebaseInitializationError);
      assert.match(result.error.message, /different project/);
      assert.equal(result.auth, null);
      assert.equal(result.db, null);
      // The mismatched app is discarded; no client is created and nothing is retried.
      assert.deepEqual(calls.map(([name]) => name), ['initializeApp', 'deleteApp']);
    }
  });

  test('the SDK receives a copy of the validated configuration', () => {
    const { sdk, calls } = mockSdk();
    const result = initializeFirebaseClients(productionEnv(), sdk);
    assert.notEqual(calls[0][1], result.environment.config);
    assert.ok(Object.isFrozen(result));
  });

  test('unexpected errors are not swallowed', () => {
    const env = productionEnv();
    Object.defineProperty(env, 'VITE_FIREBASE_API_KEY', { get: () => { throw new TypeError('synthetic failure'); } });
    assert.throws(() => initializeFirebaseClients(env, mockSdk().sdk), TypeError);
  });
});

// ---------------------------------------------------------------------------------------------
describe('Firebase SDK failures after validation (L-A)', () => {
  const STEPS = ['initializeApp', 'getAuth', 'getFirestore', 'connectAuthEmulator', 'connectFirestoreEmulator'];
  const CASES = [
    ['emulator', emulatorEnv, 'demo-route2unikl', STEPS],
    ['staging', stagingEnv, STAGING_ID, STEPS.slice(0, 3)],
    ['production', productionEnv, 'route2unikl', STEPS.slice(0, 3)],
  ];

  // The not-initialised state, as seen by firebase.js and therefore by main.jsx.
  const assertSafeFailure = (result) => {
    assert.equal(result.ok, false);
    assert.equal(result.reason, INITIALIZATION_FAILURE);
    assert.ok(result.error instanceof FirebaseInitializationError);
    assert.equal(result.error.message, INITIALIZATION_FAILED_MESSAGE);
    assert.equal(result.error.cause, undefined, 'the SDK error must not be attached');
    assert.equal(result.app, null);
    assert.equal(result.auth, null);
    assert.equal(result.db, null);
    assert.equal(result.environment, null);
    assert.equal(result.useEmulators, false);
    assert.ok(Object.isFrozen(result));
    const exported = firebaseModuleExports(result);
    assert.deepEqual(exported, {
      auth: null,
      db: null,
      useEmulators: false,
      firebaseEnvironment: null,
      firebaseConfigError: INITIALIZATION_FAILED_MESSAGE,
      firebaseErrorKind: INITIALIZATION_FAILURE,
    });
    for (const text of [result.error.message, result.error.stack ?? '', JSON.stringify(exported)]) {
      assert.ok(!text.includes('SYNTHETIC-SDK-DETAIL'), 'the SDK error text must never be exposed');
      assert.ok(!text.includes('synthetic-production-api-key'), 'no configuration value may be exposed');
    }
  };

  // Calls up to and including the failing step, then the discard of the app if one was created.
  const expectedCalls = (steps, failingStep) => {
    const index = steps.indexOf(failingStep);
    return [...steps.slice(0, index + 1), ...(index > 0 ? ['deleteApp'] : [])];
  };

  const runFailure = (envFactory, failAt) => {
    const env = envFactory();
    const { sdk, calls } = mockSdk({ failAt });
    const result = initializeFirebaseClients(env, sdk);
    return { env, calls, result };
  };

  const assertSingleValidatedInitialisation = (env, calls, projectId) => {
    const initialisations = calls.filter(([name]) => name === 'initializeApp');
    assert.equal(initialisations.length, 1, 'exactly one initializeApp call: no retry');
    assert.deepEqual(initialisations[0][1], resolveFirebaseEnvironment(env).config, 'only the validated configuration');
    assert.equal(initialisations[0][1].projectId, projectId, 'never another project');
    for (const [name, discardedProject] of calls.filter(([name]) => name === 'deleteApp')) {
      assert.equal(name, 'deleteApp');
      assert.equal(discardedProject, projectId);
    }
  };

  test('initializeApp throws: safe failure, nothing to discard, no retry', () => {
    for (const [, envFactory, projectId] of CASES) {
      const { env, calls, result } = runFailure(envFactory, 'initializeApp');
      assertSafeFailure(result);
      assert.deepEqual(calls.map(([name]) => name), ['initializeApp']);
      assertSingleValidatedInitialisation(env, calls, projectId);
    }
  });

  test('getAuth throws: safe failure, Firestore never created, the app discarded', () => {
    for (const [, envFactory, projectId] of CASES) {
      const { env, calls, result } = runFailure(envFactory, 'getAuth');
      assertSafeFailure(result);
      assert.deepEqual(calls.map(([name]) => name), ['initializeApp', 'getAuth', 'deleteApp']);
      assertSingleValidatedInitialisation(env, calls, projectId);
    }
  });

  test('getFirestore throws: safe failure, the Auth client is not returned, the app discarded', () => {
    for (const [, envFactory, projectId] of CASES) {
      const { env, calls, result } = runFailure(envFactory, 'getFirestore');
      assertSafeFailure(result);
      assert.deepEqual(calls.map(([name]) => name), ['initializeApp', 'getAuth', 'getFirestore', 'deleteApp']);
      assertSingleValidatedInitialisation(env, calls, projectId);
    }
  });

  test('an emulator connector throws: the not-fully-connected clients are never returned', () => {
    for (const step of ['connectAuthEmulator', 'connectFirestoreEmulator']) {
      const { env, calls, result } = runFailure(emulatorEnv, step);
      assertSafeFailure(result);
      assert.deepEqual(calls.map(([name]) => name), expectedCalls(STEPS, step));
      assertSingleValidatedInitialisation(env, calls, 'demo-route2unikl');
    }
  });

  test('every step in every environment fails closed in the same way', () => {
    for (const [, envFactory, projectId, steps] of CASES) {
      for (const step of steps) {
        const { env, calls, result } = runFailure(envFactory, step);
        assertSafeFailure(result);
        assert.deepEqual(calls.map(([name]) => name), expectedCalls(steps, step), step);
        assertSingleValidatedInitialisation(env, calls, projectId);
      }
    }
  });

  test('a missing Auth or Firestore client counts as a failure, never as partial success', () => {
    for (const [, envFactory] of CASES) {
      for (const emptyFrom of ['getAuth', 'getFirestore']) {
        const { sdk, calls } = mockSdk({ emptyFrom });
        const result = initializeFirebaseClients(envFactory(), sdk);
        assertSafeFailure(result);
        assert.ok(!calls.some(([name]) => name.startsWith('connect')), 'no emulator connection after an empty client');
        assert.equal(calls.at(-1)[0], 'deleteApp');
      }
    }
  });

  test('a failing deleteApp (thrown or rejected) changes nothing and is not left unhandled', async () => {
    const unhandled = [];
    const onUnhandled = (reason) => unhandled.push(reason);
    globalThis.process.on('unhandledRejection', onUnhandled);
    try {
      for (const deleteAppFails of ['throw', 'reject']) {
        const { sdk, calls } = mockSdk({ failAt: 'getAuth', deleteAppFails });
        assertSafeFailure(initializeFirebaseClients(productionEnv(), sdk));
        assert.deepEqual(calls.map(([name]) => name), ['initializeApp', 'getAuth', 'deleteApp']);
      }
      await new Promise((resolve) => setTimeout(resolve, 10));
      assert.deepEqual(unhandled, []);
    } finally {
      globalThis.process.off('unhandledRejection', onUnhandled);
    }
  });

  test('valid configurations still succeed, discard nothing and export the clients', () => {
    for (const [name, envFactory, projectId, steps] of CASES) {
      const { sdk, calls, authClient, dbClient } = mockSdk();
      const result = initializeFirebaseClients(envFactory(), sdk);
      assert.equal(result.ok, true, name);
      assert.equal(result.reason, null);
      assert.deepEqual(calls.map(([call]) => call), steps, name);
      assert.ok(!calls.some(([call]) => call === 'deleteApp'));
      assert.deepEqual(firebaseModuleExports(result), {
        auth: authClient,
        db: dbClient,
        useEmulators: name === 'emulator',
        firebaseEnvironment: name,
        firebaseConfigError: null,
        firebaseErrorKind: null,
      });
      assert.equal(result.environment.projectId, projectId);
    }
  });
});

// ---------------------------------------------------------------------------------------------
describe('firebaseModuleExports (what firebase.js exports to the app)', () => {
  test('a configuration failure exports no client and its own variable-name message', () => {
    const exported = firebaseModuleExports(initializeFirebaseClients({ DEV: true, ...PRODUCTION_VALUES }, mockSdk().sdk));
    assert.equal(exported.auth, null);
    assert.equal(exported.db, null);
    assert.equal(exported.useEmulators, false);
    assert.equal(exported.firebaseErrorKind, CONFIGURATION_FAILURE);
    assert.match(exported.firebaseConfigError, /VITE_ROUTE2UNIKL_ENV must be set explicitly/);
  });

  test('an incomplete, malformed or foreign result never exports a client or foreign text', () => {
    const someEnvironment = resolveFirebaseEnvironment(productionEnv());
    const client = { kind: 'should-not-be-exported' };
    const results = [
      undefined,
      null,
      {},
      { ok: true },
      { ok: true, auth: client, db: null, environment: someEnvironment },
      { ok: true, auth: null, db: client, environment: someEnvironment },
      { ok: true, auth: client, db: client, environment: null },
      { ok: 'true', auth: client, db: client, environment: someEnvironment },
      { ok: false, auth: client, db: client, environment: someEnvironment, error: new Error(SDK_ERROR_TEXT) },
      { ok: false, reason: CONFIGURATION_FAILURE, error: new TypeError(SDK_ERROR_TEXT) },
    ];
    for (const result of results) {
      const exported = firebaseModuleExports(result);
      assert.equal(exported.auth, null);
      assert.equal(exported.db, null);
      assert.equal(exported.useEmulators, false);
      assert.equal(exported.firebaseEnvironment, null);
      assert.equal(exported.firebaseConfigError, INITIALIZATION_FAILED_MESSAGE);
      assert.equal(exported.firebaseErrorKind, INITIALIZATION_FAILURE);
      assert.ok(!JSON.stringify(exported).includes('SYNTHETIC-SDK-DETAIL'));
      assert.ok(Object.isFrozen(exported));
    }
  });
});

// ---------------------------------------------------------------------------------------------
// Firebase SDK functions that create, find or configure an app or a client. Outside firebase.js,
// no source file may import (under any name), re-export or call them.
const FIREBASE_CLIENT_FACTORIES = Object.freeze([
  'initializeApp', 'deleteApp', 'getApp', 'getApps',
  'initializeAuth', 'getAuth', 'connectAuthEmulator',
  'initializeFirestore', 'getFirestore', 'connectFirestoreEmulator',
]);

// Code only: block comments and whole-line // comments are removed so that explanations do not count.
const code = (source) => source.replace(/\/\*[\s\S]*?\*\//g, '').replace(/^\s*\/\/.*$/gm, '');

// Ways a source file could reach the Firebase SDK's app or client factories.
const firebaseClientProblems = (source) => {
  const text = code(source);
  const problems = [];
  // A statement starts a line or follows a semicolon, so a word "import" inside a comment is not one.
  const statements = /(?:^|;)[ \t]*(import|export)\s+([^;]*?)\s*\bfrom\s*['"]([^'"]+)['"]/gm;
  for (const [, keyword, clause, module] of text.matchAll(statements)) {
    if (!/^firebase(\/|$)/.test(module)) continue;
    if (clause.includes('*')) {
      problems.push(`${keyword} * from ${module}`);
      continue;
    }
    const named = /\{([^}]*)\}/.exec(clause);
    const outsideBraces = clause.replace(/\{[^}]*\}/, '').replace(/,/g, '').trim();
    if (keyword === 'import' && outsideBraces !== '') {
      problems.push(`default import from ${module}`);
    }
    for (const specifier of named ? named[1].split(',') : []) {
      const imported = specifier.trim().split(/\s+as\s+/)[0].trim();
      if (FIREBASE_CLIENT_FACTORIES.includes(imported)) {
        problems.push(`${keyword} ${imported} from ${module}`);
      }
    }
  }
  if (/\bimport\s*\(\s*['"`]firebase(\/|['"`])/.test(text)) problems.push('dynamic import of firebase');
  if (/\brequire\s*\(\s*['"`]firebase(\/|['"`])/.test(text)) problems.push('require of firebase');
  if (new RegExp(`\\b(${FIREBASE_CLIENT_FACTORIES.join('|')})\\s*\\(`).test(text)) problems.push('direct call');
  return problems;
};

describe('firebaseClientProblems (the source scanner itself)', () => {
  test('detects aliased, multi-line, namespace, default, re-exported and dynamic access', () => {
    const flagged = [
      "import { getAuth as auth2 } from 'firebase/auth';",
      'import {\n  signOut,\n  getFirestore as firestoreFor,\n} from "firebase/firestore"',
      "import { initializeApp as boot } from 'firebase/app'",
      "import { getApps } from 'firebase/app';",
      "import { initializeAuth, browserLocalPersistence } from 'firebase/auth';",
      "import * as fb from 'firebase/app';",
      "import firebase from 'firebase/compat/app';",
      "export { initializeApp } from 'firebase/app';",
      "export * from 'firebase/firestore';",
      "const sdk = await import('firebase/auth');",
      "const { getAuth } = require('firebase/auth');",
      "const a = 1; import { getAuth as g } from 'firebase/auth';",
      'const auth = getAuth();',
      'const app = something.initializeApp(config);',
    ];
    for (const source of flagged) {
      assert.notDeepEqual(firebaseClientProblems(source), [], source);
    }
  });

  test('accepts the ordinary uses of the shared clients', () => {
    const clean = [
      "import { signOut, onAuthStateChanged } from 'firebase/auth';",
      "import { doc, getDoc, setDoc } from 'firebase/firestore';",
      "import { auth, db } from '../firebase';",
      "import { getApplicationName } from './utils';",
      '// getAuth() is created in firebase.js only\nconst x = 1;',
      '/* initializeApp(config) lives in firebase.js */\nconst y = 2;',
      "import './index.css';",
      // Trailing comments containing the word "import" (as in pages/user/Dashboard.jsx).
      "import { db, auth } from '../../firebase'; // 1. Added auth import\nimport { collection, getDocs } from 'firebase/firestore'; // 2. Added imports",
    ];
    for (const source of clean) {
      assert.deepEqual(firebaseClientProblems(source), [], source);
    }
  });
});

describe('firebase.js and main.jsx wiring (static source checks)', () => {
  const srcDir = fileURLToPath(new URL('..', import.meta.url));
  const read = (relative) => readFileSync(join(srcDir, relative), 'utf8');
  const firebaseSource = code(read('firebase.js'));

  test('firebase.js reads no VITE_* variable from import.meta.env, only the validated browser constant (M6-2)', () => {
    // Every variable reaches the browser only through __ROUTE2UNIKL_BROWSER_ENV__ (utils/browserEnvironment.js),
    // which holds the selected environment's variables alone; import.meta.env supplies only Vite's DEV flag.
    for (const name of ENVIRONMENT_VARIABLE_NAMES.filter((variable) => variable !== 'DEV')) {
      assert.ok(!firebaseSource.includes(`import.meta.env.${name}`), name);
    }
    assert.deepEqual([...new Set(firebaseSource.match(/import\.meta\.env\.[A-Z_][A-Z0-9_]*/g))], ['import.meta.env.DEV']);
    assert.match(firebaseSource, /\{ \.\.\.__ROUTE2UNIKL_BROWSER_ENV__, DEV: import\.meta\.env\.DEV \}/);
    assert.match(firebaseSource, /if \(__ROUTE2UNIKL_BROWSER_ENV_ERROR__\) \{\s*throw new FirebaseEnvironmentError/);
  });

  test('firebase.js never reads the whole import.meta.env object', () => {
    assert.doesNotMatch(firebaseSource, /import\.meta\.env(?!\.[A-Z_][A-Z0-9_]*)/);
  });

  test('firebase.js initialises only through the validating helper', () => {
    assert.match(firebaseSource, /initializeFirebaseClients\(/);
    assert.match(firebaseSource, /firebaseModuleExports\(firebase\)/);
    assert.doesNotMatch(firebaseSource, new RegExp(`\\b(${FIREBASE_CLIENT_FACTORIES.join('|')})\\s*\\(`));
  });

  test('firebase.js imports exactly the SDK functions it hands to the helper, without aliases', () => {
    const imported = [];
    for (const [, clause, module] of firebaseSource.matchAll(/(?:^|;)[ \t]*import\s+([^;]*?)\s*\bfrom\s*['"]([^'"]+)['"]/gm)) {
      if (!/^firebase(\/|$)/.test(module)) continue;
      assert.ok(!clause.includes('*') && !/\bas\b/.test(clause), `no namespace or aliased import: ${clause}`);
      imported.push(...(/\{([^}]*)\}/.exec(clause)?.[1].split(',').map((name) => name.trim()).filter(Boolean) ?? []));
    }
    assert.deepEqual(imported.sort(), ['connectAuthEmulator', 'connectFirestoreEmulator', 'deleteApp', 'getAuth',
      'getFirestore', 'initializeApp']);
    assert.ok(!/\bimport\s*\(/.test(firebaseSource), 'no dynamic import');
  });

  test('the validating helper never imports the Firebase SDK itself', () => {
    const problems = firebaseClientProblems(read(join('utils', 'firebaseEnvironment.js')))
      .filter((problem) => problem !== 'direct call'); // it calls the injected sdk.initializeApp(...)
    assert.deepEqual(problems, []);
    assert.doesNotMatch(code(read(join('utils', 'firebaseEnvironment.js'))), /from\s*['"]firebase/);
  });

  test('no other source file creates, finds or configures Firebase apps or clients', () => {
    const exempt = new Set(['firebase.js', join('utils', 'firebaseEnvironment.js')]);
    const offenders = [];
    const walk = (relative) => {
      for (const entry of readdirSync(join(srcDir, relative))) {
        const path = join(relative, entry);
        if (statSync(join(srcDir, path)).isDirectory()) {
          walk(path);
        } else if (/\.jsx?$/.test(entry) && !entry.endsWith('.test.js') && !exempt.has(path)) {
          const problems = firebaseClientProblems(read(path));
          if (problems.length > 0) offenders.push(`${path}: ${problems.join('; ')}`);
        }
      }
    };
    walk('');
    assert.deepEqual(offenders, []);
  });

  test('main.jsx renders only the error page when Firebase is not available', () => {
    const mainSource = read('main.jsx');
    assert.match(mainSource, /import \{ firebaseConfigError, firebaseErrorKind \} from '\.\/firebase'/);
    assert.match(mainSource, /import FirebaseConfigurationError from '\.\/components\/FirebaseConfigurationError\.js'/);
    assert.match(mainSource,
      /firebaseConfigError \? <FirebaseConfigurationError message=\{firebaseConfigError\} kind=\{firebaseErrorKind\} \/> : <App \/>/);
    // App (and so every route, signed-in or not) is rendered in exactly one place: the success branch.
    assert.equal(mainSource.match(/<App\b/g).length, 1);
  });
});

describe('App Check site key (M6-3D): optional, staging-only, well-formed, public', () => {
  const KEY = 'synthetic-site-key-0123456789abcdefghij';
  test('accepted in staging when well-formed, optional, and refused everywhere else', async () => {
    const { STAGING_APP_CHECK_SITE_KEY_VARIABLE: NAME } = await import('./firebaseEnvironment.js');
    assert.equal(resolveFirebaseEnvironment(stagingEnv({ [NAME]: KEY })).environment, 'staging');
    assert.equal(resolveFirebaseEnvironment(stagingEnv()).environment, 'staging');
    for (const bad of ['', 'short', 'has spaces in the key value here', `${KEY}!`, 'x'.repeat(101)]) {
      assertRefused(stagingEnv({ [NAME]: bad }), new RegExp(`${NAME} must be a reCAPTCHA Enterprise site key`));
    }
    assertRefused(stagingEnv({ [NAME]: PRODUCTION_VALUES.VITE_FIREBASE_API_KEY }), /repeats a production configuration value/);
    assertRefused(productionEnv({ [NAME]: KEY }), /must not be set in production mode/);
    assertRefused(emulatorEnv({ [NAME]: KEY }), /must not be set in emulator mode/);
  });
});

describe('local staging (M6-3F): dev server only, real staging project, loopback backend', () => {
  const TOKEN = '0f1e2d3c-4b5a-4987-a654-3210fedcba98';
  const local = (extra = {}) => stagingEnv({ DEV: true, VITE_ROUTE2UNIKL_LOCAL_STAGING: 'true',
    VITE_ROUTE2UNIKL_API_BASE_URL: 'http://127.0.0.1:8001', ...extra });

  test('accepted in the dev server with a loopback API; the staging Firebase project is unchanged', async () => {
    const { resolveApiBaseUrl } = await import('./apiBaseUrl.js');
    const resolved = resolveFirebaseEnvironment(local({ VITE_LOCAL_STAGING_APP_CHECK_DEBUG_TOKEN: TOKEN }));
    assert.equal(resolved.environment, 'staging');
    assert.equal(resolved.useEmulators, false);
    assert.equal(resolveApiBaseUrl(local()), 'http://127.0.0.1:8001');
    assert.equal(resolveApiBaseUrl(local({ VITE_ROUTE2UNIKL_API_BASE_URL: 'http://localhost:8001' })), 'http://localhost:8001');
    for (const bad of ['https://api.example.edu.my', 'http://127.0.0.1', 'http://192.168.1.5:8001']) {
      assert.throws(() => resolveApiBaseUrl(local({ VITE_ROUTE2UNIKL_API_BASE_URL: bad })), /loopback address with a port in local staging/);
    }
  });

  test('never in a build, never with another value, never outside staging; the token needs local staging', async () => {
    const { resolveApiBaseUrl } = await import('./apiBaseUrl.js');
    assertRefused(local({ DEV: false }), /only in the Vite dev server/);
    assertRefused(local({ VITE_ROUTE2UNIKL_LOCAL_STAGING: 'yes' }), /must be exactly 'true'/);
    assertRefused(stagingEnv({ VITE_LOCAL_STAGING_APP_CHECK_DEBUG_TOKEN: TOKEN }), /allowed only with VITE_ROUTE2UNIKL_LOCAL_STAGING=true/);
    assertRefused(local({ VITE_LOCAL_STAGING_APP_CHECK_DEBUG_TOKEN: 'not-a-uuid' }), /must be an App Check debug token/);
    assertRefused(productionEnv({ VITE_ROUTE2UNIKL_LOCAL_STAGING: 'true' }), /must not be set in production mode/);
    assertRefused(productionEnv({ VITE_LOCAL_STAGING_APP_CHECK_DEBUG_TOKEN: TOKEN }), /must not be set in production mode/);
    assertRefused(emulatorEnv({ VITE_ROUTE2UNIKL_LOCAL_STAGING: 'true' }), /must not be set in emulator mode/);
    // Hosted staging keeps https-only: a loopback API without the local flag is refused.
    assert.throws(() => resolveApiBaseUrl(stagingEnv({ VITE_ROUTE2UNIKL_API_BASE_URL: 'http://127.0.0.1:8001' })), /must use https/);
  });
});
