// frontend/src/utils/browserEnvironment.test.js — node --test src/utils/browserEnvironment.test.js
//
// M6-2 completion: strict per-environment isolation of what reaches the browser. Synthetic values only.
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  BROWSER_ENV_ERROR_GLOBAL, BROWSER_ENV_GLOBAL, BROWSER_ENV_PREFIX, EXPOSED_VARIABLES, browserEnvironmentDefines,
  selectBrowserEnvironment,
} from './browserEnvironment.js';
import {
  ENVIRONMENT_VARIABLE_NAMES, PRODUCTION_CONFIG_VARIABLES, STAGING_CONFIG_VARIABLES, STAGING_PROJECT_VARIABLE,
} from './firebaseEnvironment.js';

const STAGING_ID = 'r2u-staging-test';
// What frontend/.env holds in every mode (synthetic stand-ins for the public production web configuration).
const DOT_ENV = Object.freeze({
  VITE_FIREBASE_API_KEY: 'synthetic-production-api-key',
  VITE_FIREBASE_AUTH_DOMAIN: 'route2unikl.firebaseapp.com',
  VITE_FIREBASE_PROJECT_ID: 'route2unikl',
  VITE_FIREBASE_STORAGE_BUCKET: 'route2unikl.firebasestorage.app',
  VITE_FIREBASE_MESSAGING_SENDER_ID: '200000000002',
  VITE_FIREBASE_APP_ID: '1:200000000002:web:fedcba9876543210',
});
const STAGING = Object.freeze({
  VITE_ROUTE2UNIKL_ENV: 'staging',
  VITE_ROUTE2UNIKL_API_BASE_URL: 'https://api.staging.example.test',
  VITE_ROUTE2UNIKL_STAGING_PROJECT_ID: STAGING_ID,
  VITE_STAGING_FIREBASE_API_KEY: 'synthetic-staging-api-key',
  VITE_STAGING_FIREBASE_AUTH_DOMAIN: `${STAGING_ID}.firebaseapp.com`,
  VITE_STAGING_FIREBASE_PROJECT_ID: STAGING_ID,
  VITE_STAGING_FIREBASE_STORAGE_BUCKET: `${STAGING_ID}.firebasestorage.app`,
  VITE_STAGING_FIREBASE_MESSAGING_SENDER_ID: '100000000001',
  VITE_STAGING_FIREBASE_APP_ID: '1:100000000001:web:0123456789abcdef',
});
const PRODUCTION = Object.freeze({ VITE_ROUTE2UNIKL_ENV: 'production', VITE_ROUTE2UNIKL_API_BASE_URL: 'https://api.example.test' });
const EMULATOR = Object.freeze({ VITE_ROUTE2UNIKL_ENV: 'emulator', VITE_USE_FIREBASE_EMULATORS: 'true' });

const productionValues = Object.values(DOT_ENV);
const without = (env, name) => Object.fromEntries(Object.entries(env).filter(([key]) => key !== name));
const stagingValues = Object.values(STAGING).filter((value) => value !== 'staging');

describe('selectBrowserEnvironment: only the selected environment reaches the browser', () => {
  test('staging: never a production value, although frontend/.env holds them', () => {
    const selection = selectBrowserEnvironment({ ...DOT_ENV, ...STAGING }, { dev: false });
    assert.equal(selection.error, null);
    assert.equal(selection.environment, 'staging');
    assert.deepEqual(selection.variables, STAGING);
    const shipped = JSON.stringify(browserEnvironmentDefines(selection));
    for (const name of Object.values(PRODUCTION_CONFIG_VARIABLES)) assert.ok(!shipped.includes(name), name);
    for (const value of productionValues) assert.ok(!shipped.includes(value), 'a production value would be shipped');
  });

  test('production: never a staging or emulator value', () => {
    const selection = selectBrowserEnvironment({ ...DOT_ENV, ...PRODUCTION }, { dev: false });
    assert.equal(selection.error, null);
    assert.deepEqual(selection.variables, { ...PRODUCTION, ...DOT_ENV });
    const shipped = JSON.stringify(browserEnvironmentDefines(selection));
    for (const name of [STAGING_PROJECT_VARIABLE, ...Object.values(STAGING_CONFIG_VARIABLES), 'VITE_USE_FIREBASE_EMULATORS']) {
      assert.ok(!shipped.includes(name), name);
    }
    assert.ok(!shipped.includes('demo-'), 'no emulator project');
  });

  test('emulator (dev server only): no Firebase value at all, the fixed demo configuration is used', () => {
    const selection = selectBrowserEnvironment({ ...DOT_ENV, ...EMULATOR }, { dev: true });
    assert.equal(selection.error, null);
    assert.deepEqual(selection.variables, EMULATOR);
    const shipped = JSON.stringify(browserEnvironmentDefines(selection));
    for (const value of productionValues) assert.ok(!shipped.includes(value), 'a production value would reach the dev browser');
    assert.match(selectBrowserEnvironment({ ...DOT_ENV, ...EMULATOR }, { dev: false }).error, /only in the Vite dev server/);
  });

  test('the full cross-environment checks run in Node, where every variable is visible', () => {
    const refused = (env, dev, pattern) => {
      const selection = selectBrowserEnvironment(env, { dev });
      assert.match(selection.error ?? '', pattern);
      assert.deepEqual(selection.variables, {}, 'a refused configuration exposes nothing');
      assert.equal(selection.environment, null);
      for (const value of [...productionValues, ...stagingValues]) {
        assert.ok(!selection.error.includes(value), 'the reason names variables, never values');
      }
    };
    // Production inheriting staging or emulator settings.
    refused({ ...DOT_ENV, ...PRODUCTION, VITE_STAGING_FIREBASE_API_KEY: 'x' }, false, /must not be set in production mode/);
    refused({ ...DOT_ENV, ...PRODUCTION, [STAGING_PROJECT_VARIABLE]: STAGING_ID }, false, /must not be set in production mode/);
    refused({ ...DOT_ENV, ...PRODUCTION, VITE_USE_FIREBASE_EMULATORS: 'true' }, false, /contradicts/);
    // Staging inheriting or copying production values (mixed), or a mismatched project.
    refused({ ...DOT_ENV, ...STAGING, VITE_STAGING_FIREBASE_API_KEY: DOT_ENV.VITE_FIREBASE_API_KEY }, false, /repeats a production/);
    refused({ ...DOT_ENV, ...STAGING, VITE_STAGING_FIREBASE_PROJECT_ID: 'r2u-other-project' }, false, /must equal/);
    refused({ ...DOT_ENV, ...STAGING, VITE_STAGING_FIREBASE_AUTH_DOMAIN: 'route2unikl.firebaseapp.com' }, false, /own domain/);
    refused({ ...DOT_ENV, ...STAGING, VITE_USE_FIREBASE_EMULATORS: 'true' }, false, /contradicts/);
    refused(without({ ...DOT_ENV, ...STAGING }, 'VITE_STAGING_FIREBASE_APP_ID'), false, /VITE_STAGING_FIREBASE_APP_ID must be set/);
    // Production missing or mismatched.
    refused(without({ ...DOT_ENV, ...PRODUCTION }, 'VITE_FIREBASE_APP_ID'), false, /VITE_FIREBASE_APP_ID must be set/);
    refused({ ...DOT_ENV, ...PRODUCTION, VITE_FIREBASE_STORAGE_BUCKET: `${STAGING_ID}.firebasestorage.app` }, false, /own bucket/);
    // Emulator with staging settings; no selector; API address missing in a cloud mode.
    refused({ ...DOT_ENV, ...without(STAGING, 'VITE_ROUTE2UNIKL_ENV'), ...EMULATOR }, true, /must not be set in emulator mode/);
    refused({ ...DOT_ENV }, false, /must be set explicitly/);
    refused({ ...DOT_ENV, VITE_ROUTE2UNIKL_ENV: 'production' }, false, /VITE_ROUTE2UNIKL_API_BASE_URL must be set/);
  });

  test('every variable firebase.js may need is exposed in exactly the environments that use it', () => {
    const all = new Set(Object.values(EXPOSED_VARIABLES).flat());
    for (const name of ENVIRONMENT_VARIABLE_NAMES.filter((variable) => variable !== 'DEV')) assert.ok(all.has(name), name);
    for (const name of Object.values(PRODUCTION_CONFIG_VARIABLES)) {
      assert.ok(!EXPOSED_VARIABLES.staging.includes(name) && !EXPOSED_VARIABLES.emulator.includes(name), name);
    }
    for (const name of [STAGING_PROJECT_VARIABLE, ...Object.values(STAGING_CONFIG_VARIABLES)]) {
      assert.ok(!EXPOSED_VARIABLES.production.includes(name) && !EXPOSED_VARIABLES.emulator.includes(name), name);
    }
  });

  test('the defines are JSON source text for exactly two constants', () => {
    const defines = browserEnvironmentDefines(selectBrowserEnvironment({ ...DOT_ENV, ...STAGING }, { dev: false }));
    assert.deepEqual(Object.keys(defines).sort(), [BROWSER_ENV_ERROR_GLOBAL, BROWSER_ENV_GLOBAL].sort());
    assert.deepEqual(JSON.parse(defines[BROWSER_ENV_GLOBAL]), STAGING);
    assert.equal(JSON.parse(defines[BROWSER_ENV_ERROR_GLOBAL]), null);
  });
});

describe('source: Vite exposes nothing by itself and no module reads VITE_* from import.meta.env', () => {
  const here = fileURLToPath(new URL('.', import.meta.url));
  const src = join(here, '..');
  const read = (path) => readFileSync(path, 'utf8');

  test('vite.config.js: envPrefix matches no variable; the selection is the only source', () => {
    const config = read(join(src, '..', 'vite.config.js'));
    assert.match(config, /envPrefix: BROWSER_ENV_PREFIX/);
    assert.match(config, /define: browserEnvironmentDefines\(selection\)/);
    assert.match(config, /if \(build\) throw new Error\(`Route2UniKL build refused/);
    // M6-3F: the local-staging dev server never shares the emulator dev server's dependency cache.
    // M6-4 P0A: the local-production dev server has its own cache as well.
    assert.match(config, /cacheDir: localStaging \? 'node_modules\/\.vite-local-staging'\s*: localProduction \? 'node_modules\/\.vite-local-production' : 'node_modules\/\.vite'/);
    assert.ok(!BROWSER_ENV_PREFIX.startsWith('VITE_') && BROWSER_ENV_PREFIX.length > 0);
  });

  test('no source file reads a VITE_* variable through import.meta.env', () => {
    const files = [];
    const walk = (dir) => {
      for (const entry of readdirSync(dir)) {
        const path = join(dir, entry);
        if (statSync(path).isDirectory()) walk(path);
        else if (/\.(js|jsx)$/.test(entry) && !entry.endsWith('.test.js')) files.push(path);
      }
    };
    walk(src);
    assert.ok(files.length > 20);
    for (const file of files) {
      assert.doesNotMatch(read(file), /import\.meta\.env\.VITE_|import\.meta\.env\[/, file);
    }
  });
});

describe('local staging (M6-3F) in the build pipeline', () => {
  test('a build with the local-staging flag or a debug token is refused; the dev server receives them', () => {
    const local = { ...DOT_ENV, ...STAGING, VITE_ROUTE2UNIKL_API_BASE_URL: 'http://127.0.0.1:8001',
      VITE_ROUTE2UNIKL_LOCAL_STAGING: 'true', VITE_LOCAL_STAGING_APP_CHECK_DEBUG_TOKEN: '0f1e2d3c-4b5a-4987-a654-3210fedcba98' };
    assert.match(selectBrowserEnvironment(local, { dev: false }).error, /only in the Vite dev server/);
    const dev = selectBrowserEnvironment(local, { dev: true });
    assert.equal(dev.error, null);
    assert.equal(dev.variables.VITE_ROUTE2UNIKL_LOCAL_STAGING, 'true');
    for (const value of productionValues) assert.ok(!JSON.stringify(dev.variables).includes(value));
  });
});
