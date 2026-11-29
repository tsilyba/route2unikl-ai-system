// frontend/src/utils/firebaseEmulator.test.js
//
// The emulator settings: demo project, no production configuration value, loopback hosts.
// Environment selection is tested in firebaseEnvironment.test.js (M3D-0B.1).
// Pure functions only: no browser, Firebase or network. Run from the frontend folder:
//   node --test src/utils/firebaseEmulator.test.js
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import {
  AUTH_EMULATOR_URL,
  EMULATOR_PROJECT_ID,
  FIRESTORE_EMULATOR_HOST,
  FIRESTORE_EMULATOR_PORT,
  emulatorFirebaseConfig,
} from './firebaseEmulator.js';

// Placeholder values only; never real configuration.
const PRODUCTION_ENV = {
  VITE_FIREBASE_API_KEY: 'production-api-key-placeholder',
  VITE_FIREBASE_AUTH_DOMAIN: 'production.example.test',
  VITE_FIREBASE_PROJECT_ID: 'production-project-placeholder',
  VITE_FIREBASE_STORAGE_BUCKET: 'production-bucket-placeholder',
  VITE_FIREBASE_MESSAGING_SENDER_ID: 'production-sender-placeholder',
  VITE_FIREBASE_APP_ID: 'production-app-id-placeholder',
};

describe('emulator configuration', () => {
  test('uses the demo project and no production value', () => {
    const config = emulatorFirebaseConfig();
    assert.equal(EMULATOR_PROJECT_ID, 'demo-route2unikl');
    assert.equal(config.projectId, EMULATOR_PROJECT_ID);
    assert.ok(config.projectId.startsWith('demo-'));
    assert.notEqual(config.projectId, 'route2unikl');
    for (const value of Object.values(config)) {
      assert.ok(!Object.values(PRODUCTION_ENV).includes(value), value);
      assert.ok(!String(value).includes('route2unikl') || String(value).includes('demo-route2unikl'), value);
    }
    assert.equal(config.storageBucket, undefined);
    assert.equal(config.messagingSenderId, undefined);
  });

  test('is unchanged since M3B-1B-P1-B2B/C', () => {
    assert.deepEqual(emulatorFirebaseConfig(), {
      apiKey: 'demo-api-key',
      authDomain: 'demo-route2unikl.firebaseapp.com',
      projectId: 'demo-route2unikl',
      appId: 'demo-app-id',
    });
  });

  test('emulator hosts are loopback and match firebase.json', () => {
    assert.equal(AUTH_EMULATOR_URL, 'http://127.0.0.1:9099');
    assert.equal(FIRESTORE_EMULATOR_HOST, '127.0.0.1');
    assert.equal(FIRESTORE_EMULATOR_PORT, 8080);
  });
});
