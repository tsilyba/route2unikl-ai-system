// frontend/src/utils/buildManifest.test.js — node --test src/utils/buildManifest.test.js
//
// M6-3D: the build manifest and the Firebase Hosting deploy guard. Synthetic project IDs; no Firebase CLI or network.
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import {
  BUILD_MANIFEST_FILE, BUILD_MANIFEST_FORMAT, PRODUCTION_HOSTING_DEPLOY_AUTHORISED, buildManifest, hostingDeployProblems,
} from './buildManifest.js';

const STAGING = 'r2u-staging-test';
const staging = { environment: 'staging', variables: { VITE_STAGING_FIREBASE_PROJECT_ID: STAGING, VITE_STAGING_FIREBASE_API_KEY: 'k' } };
const production = { environment: 'production', variables: { VITE_FIREBASE_PROJECT_ID: 'route2unikl', VITE_FIREBASE_API_KEY: 'k' } };
const repo = (relative) => fileURLToPath(new URL(`../../../${relative}`, import.meta.url));

describe('buildManifest: environment and public project ID only', () => {
  test('per build environment', () => {
    assert.deepEqual(buildManifest(staging), { format: BUILD_MANIFEST_FORMAT, environment: 'staging', firebaseProjectId: STAGING });
    assert.deepEqual(buildManifest(production), { format: BUILD_MANIFEST_FORMAT, environment: 'production', firebaseProjectId: 'route2unikl' });
    assert.ok(!JSON.stringify(buildManifest(staging)).includes('"k"'), 'no other value is recorded');
    assert.equal(buildManifest({ environment: 'emulator', variables: {} }), null);
    assert.equal(buildManifest({ environment: null, variables: {} }), null);
  });
});

describe('hostingDeployProblems: the right build to the right project; production locked', () => {
  test('a staging build deploys only to its own staging project', () => {
    assert.deepEqual(hostingDeployProblems(buildManifest(staging), STAGING), []);
    assert.match(hostingDeployProblems(buildManifest(staging), 'r2u-other-test').join(), /not the deploy target/);
    assert.match(hostingDeployProblems(buildManifest(staging), 'route2unikl').join(), /only a production build/);
  });

  test('production is locked, and a production build never deploys elsewhere', () => {
    assert.equal(PRODUCTION_HOSTING_DEPLOY_AUTHORISED, false);
    assert.match(hostingDeployProblems(buildManifest(production), 'route2unikl').join(), /locked/);
    assert.match(hostingDeployProblems(buildManifest(production), STAGING).join(), /only a staging build/);
  });

  test('no manifest, a foreign manifest or no explicit target stops the deploy', () => {
    for (const manifest of [null, {}, { format: 'other', environment: 'staging', firebaseProjectId: STAGING }]) {
      assert.match(hostingDeployProblems(manifest, STAGING).join(), new RegExp(BUILD_MANIFEST_FILE.replace('.', '\\.')));
    }
    for (const target of [undefined, '']) {
      assert.match(hostingDeployProblems(buildManifest(staging), target).join(), /GCLOUD_PROJECT/);
    }
  });
});

describe('firebase.json and the hook: wired together; emulators unchanged; no default project', () => {
  const config = JSON.parse(readFileSync(repo('firebase.json'), 'utf8'));

  test('Hosting serves the separate hosting build, checks it before every deploy, and routes the SPA', () => {
    assert.equal(config.hosting.public, 'frontend/dist-hosting', 'never frontend/dist');
    assert.deepEqual(config.hosting.predeploy, ['node frontend/scripts/verify-hosting-deploy.mjs']);
    assert.ok(config.hosting.ignore.includes(BUILD_MANIFEST_FILE), 'the manifest is not uploaded');
    assert.deepEqual(config.hosting.rewrites, [{ source: '**', destination: '/index.html' }]);
    const hook = readFileSync(repo('frontend/scripts/verify-hosting-deploy.mjs'), 'utf8');
    assert.match(hook, /new URL\('\.\.\/dist-hosting\/', import\.meta\.url\)/);
    assert.match(hook, /process\.env\.GCLOUD_PROJECT/);
    assert.match(hook, /process\.exit\(1\)/);
    const all = Object.fromEntries(config.hosting.headers.flatMap((rule) => rule.headers.map((h) => [`${rule.source} ${h.key}`, h.value])));
    assert.equal(all['** Cache-Control'], 'no-cache');
    assert.equal(all['/assets/** Cache-Control'], 'public, max-age=31536000, immutable');
    assert.equal(all['** X-Content-Type-Options'], 'nosniff');
  });

  test('the emulator configuration is unchanged and no project is bound by default', () => {
    assert.deepEqual(config.emulators.auth, { host: '127.0.0.1', port: 9099 });
    assert.deepEqual(config.emulators.firestore, { host: '127.0.0.1', port: 8080 });
    assert.equal(config.firestore.rules, 'firestore.rules');
    assert.equal(existsSync(repo('.firebaserc')), false, 'every deploy names --project explicitly');
  });
});
