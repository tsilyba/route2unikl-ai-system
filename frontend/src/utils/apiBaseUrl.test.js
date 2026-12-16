// frontend/src/utils/apiBaseUrl.test.js — node --test src/utils/apiBaseUrl.test.js
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { API_BASE_URL_VARIABLE, DEFAULT_EMULATOR_API_BASE_URL, resolveApiBaseUrl } from './apiBaseUrl.js';
import { FirebaseEnvironmentError } from './firebaseEnvironment.js';

const env = (environment, value) => ({ VITE_ROUTE2UNIKL_ENV: environment, ...(value === undefined ? {} : { [API_BASE_URL_VARIABLE]: value }) });
const refused = (input) => assert.throws(() => resolveApiBaseUrl(input), FirebaseEnvironmentError);

test('emulator mode keeps the local workflow and accepts only loopback addresses', () => {
  assert.equal(resolveApiBaseUrl(env('emulator')), DEFAULT_EMULATOR_API_BASE_URL);
  assert.equal(resolveApiBaseUrl(env('emulator', 'http://127.0.0.1:8001')), 'http://127.0.0.1:8001');
  for (const value of ['https://api.example.edu.my', 'http://localhost', 'http://192.168.0.5:8000', 'ftp://127.0.0.1:8000']) {
    refused(env('emulator', value));
  }
});

test('staging and production require an explicit https origin: no default, no fallback', () => {
  for (const mode of ['staging', 'production']) {
    refused(env(mode));
    refused(env(mode, ''));
    assert.equal(resolveApiBaseUrl(env(mode, 'https://api.example.edu.my')), 'https://api.example.edu.my');
    assert.equal(resolveApiBaseUrl(env(mode, 'https://api.example.edu.my:8443')), 'https://api.example.edu.my:8443');
  }
});

test('unsafe or malformed addresses are refused, and messages never repeat the value', () => {
  const bad = ['http://api.example.edu.my', 'https://localhost:8000', 'https://127.0.0.1', 'https://api.example.edu.my/',
    'https://api.example.edu.my/v1', 'https://user:pw@api.example.edu.my', 'https://api.example.edu.my?x=1',
    'https://*.example.edu.my', ' https://api.example.edu.my', 'api.example.edu.my', 'https://api'];
  for (const value of bad) {
    try {
      resolveApiBaseUrl(env('production', value));
      assert.fail(`accepted ${value}`);
    } catch (error) {
      assert.ok(error instanceof FirebaseEnvironmentError, value);
      assert.doesNotMatch(error.message, /example\.edu\.my/, 'the value is never echoed');
    }
  }
  refused({});
  refused(env('Production', 'https://api.example.edu.my'));
});

test('the API address is validated before Firebase is initialised and the client uses it', () => {
  const firebase = readFileSync(new URL('../firebase.js', import.meta.url), 'utf8');
  assert.ok(firebase.indexOf('resolveApiBaseUrl(') < firebase.indexOf('initializeFirebaseClients('), 'validated first');
  assert.match(firebase, /resolveApiBaseUrl\(browserEnv\)/, 'the address comes from the validated browser constant (M6-2)');
  const client = readFileSync(new URL('./apiClient.js', import.meta.url), 'utf8');
  assert.doesNotMatch(client, /localhost:8000/, 'no hard-coded backend address');
  assert.match(client, /apiBaseUrl/);
});
