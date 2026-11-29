// frontend/src/components/FirebaseConfigurationError.test.js
//
// Renders the Firebase error page (M3D-0B.1) with react-dom/server, already a dependency:
// no browser, Firebase or network. The inputs come from the real helper with a mocked SDK.
// Run from the frontend folder:
//   node --test src/components/FirebaseConfigurationError.test.js
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import FirebaseConfigurationError from './FirebaseConfigurationError.js';
import {
  CONFIGURATION_FAILURE,
  INITIALIZATION_FAILED_MESSAGE,
  INITIALIZATION_FAILURE,
  firebaseModuleExports,
  initializeFirebaseClients,
} from '../utils/firebaseEnvironment.js';

const SDK_ERROR_TEXT = 'SYNTHETIC-SDK-DETAIL apiKey=synthetic-production-api-key';

// The SDK must never be reached for a configuration failure.
const unreachableSdk = new Proxy({}, { get: () => () => assert.fail('the Firebase SDK must not be called') });

// A mocked SDK whose getAuth throws after a successful initializeApp.
const failingSdk = {
  initializeApp: (config) => ({ options: { ...config } }),
  deleteApp: () => Promise.resolve(),
  getAuth: () => {
    throw new Error(SDK_ERROR_TEXT);
  },
  getFirestore: () => assert.fail('getFirestore must not be reached'),
  connectAuthEmulator: () => assert.fail('connectAuthEmulator must not be reached'),
  connectFirestoreEmulator: () => assert.fail('connectFirestoreEmulator must not be reached'),
};

const renderPage = ({ firebaseConfigError, firebaseErrorKind }) =>
  renderToStaticMarkup(createElement(FirebaseConfigurationError, { message: firebaseConfigError, kind: firebaseErrorKind }));

describe('FirebaseConfigurationError page', () => {
  test('a configuration failure shows the configuration explanation and the variable name', () => {
    const exported = firebaseModuleExports(initializeFirebaseClients({ DEV: true }, unreachableSdk));
    assert.equal(exported.firebaseErrorKind, CONFIGURATION_FAILURE);
    const html = renderPage(exported);
    assert.match(html, /role="alert"/);
    assert.match(html, /Route2UniKL cannot start/);
    assert.match(html, /The frontend Firebase configuration is invalid, so Firebase was not initialised and no connection was made\./);
    assert.match(html, /VITE_ROUTE2UNIKL_ENV must be set explicitly/);
    assert.match(html, /Set VITE_ROUTE2UNIKL_ENV and the matching variables/);
  });

  test('an SDK failure shows the generic initialisation explanation, never the SDK text', () => {
    const exported = firebaseModuleExports(initializeFirebaseClients({ DEV: true, VITE_ROUTE2UNIKL_ENV: 'emulator' }, failingSdk));
    assert.equal(exported.firebaseErrorKind, INITIALIZATION_FAILURE);
    assert.equal(exported.auth, null);
    assert.equal(exported.db, null);
    const html = renderPage(exported);
    assert.match(html, /Route2UniKL cannot start/);
    assert.match(html, /Firebase could not be started for the selected environment, so the app was stopped\./);
    assert.ok(html.includes(INITIALIZATION_FAILED_MESSAGE));
    assert.ok(!html.includes('SYNTHETIC-SDK-DETAIL'));
    assert.ok(!html.includes('synthetic-production-api-key'));
    assert.doesNotMatch(html, /configuration is invalid/);
  });

  test('the message is rendered as text, never as markup', () => {
    const html = renderPage({ firebaseConfigError: '<img src=x onerror="alert(1)">', firebaseErrorKind: CONFIGURATION_FAILURE });
    assert.ok(html.includes('&lt;img src=x onerror=&quot;alert(1)&quot;&gt;'));
    assert.ok(!html.includes('<img'));
  });

  test('the page offers no way into the app', () => {
    for (const kind of [CONFIGURATION_FAILURE, INITIALIZATION_FAILURE, undefined]) {
      const html = renderPage({ firebaseConfigError: 'synthetic message', firebaseErrorKind: kind });
      for (const element of ['<a', '<form', '<button', '<input', '<script', '<iframe']) {
        assert.ok(!html.includes(element), `${element} in the ${String(kind)} page`);
      }
    }
  });
});
