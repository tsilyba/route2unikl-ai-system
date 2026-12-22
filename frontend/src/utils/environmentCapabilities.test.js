// frontend/src/utils/environmentCapabilities.test.js
//
// Account-management capabilities per frontend environment (M3D-0B.2 Step 2a): the exact matrix, fail-closed
// handling of anything else, immutability, the decision helpers, and source checks that the pages use the
// capabilities (not useEmulators) and refuse unsupported actions before any Firebase call.
// Pure functions and source text only: no browser, Firebase or network. Run from the frontend folder:
//   node --test src/utils/environmentCapabilities.test.js
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  CAPABILITY_NAMES,
  NO_CAPABILITIES,
  REGISTRATION_PLANS,
  REGISTRATION_UNAVAILABLE_MESSAGE,
  canRequestSelfDeletion,
  capabilitiesFor,
  registrationPlan,
  shouldProbeAccountAccess,
} from './environmentCapabilities.js';

const EXPECTED = Object.freeze({
  emulator: {
    backendRegistration: true,
    browserRegistration: false,
    loginAccessProbe: true,
    studentSelfDeletion: true,
    adminAccountActions: true,
    ocrSimulation: true,
  },
  // M5-2: staging offers the backend-managed workflows in the UI; the backend policy decides (404 when off).
  staging: {
    backendRegistration: true,
    browserRegistration: false,
    loginAccessProbe: true,
    studentSelfDeletion: true,
    adminAccountActions: true,
    ocrSimulation: false,
  },
  production: {                       // M6-4 P0A: no registration path; the login access probe on
    backendRegistration: false,
    browserRegistration: false,
    loginAccessProbe: true,
    studentSelfDeletion: false,
    adminAccountActions: false,
    ocrSimulation: false,
  },
});

const INVALID_ENVIRONMENTS = [
  undefined, null, '', ' ', 'Emulator', 'EMULATOR', ' emulator', 'emulator ', 'Staging', 'staging\n', 'Production',
  'PRODUCTION', 'prod', 'dev', 'development', 'test', 'local', 'route2unikl', 'demo-route2unikl',
  'constructor', '__proto__', 'toString', 'hasOwnProperty', 'valueOf', 'emulator,production',
  true, false, 0, 1, {}, [], ['emulator'], () => 'emulator', Symbol('emulator'),
];

// ---------------------------------------------------------------------------------------------
describe('capabilitiesFor: the capability matrix', () => {
  test('the capability names are exactly the agreed ones', () => {
    assert.deepEqual([...CAPABILITY_NAMES], ['backendRegistration', 'browserRegistration', 'loginAccessProbe',
      'studentSelfDeletion', 'adminAccountActions', 'ocrSimulation']);
  });

  test('each environment has exactly the agreed capabilities, as booleans', () => {
    for (const [environment, expected] of Object.entries(EXPECTED)) {
      const capabilities = capabilitiesFor(environment);
      assert.deepEqual({ ...capabilities }, expected, environment);
      assert.deepEqual(Object.keys(capabilities), [...CAPABILITY_NAMES], environment);
      for (const value of Object.values(capabilities)) assert.equal(typeof value, 'boolean');
    }
  });

  test('production enables no account-lifecycle capability and no registration; staging never the browser registration or OCR simulation', () => {
    const production = capabilitiesFor('production');
    for (const name of ['backendRegistration', 'browserRegistration', 'studentSelfDeletion', 'adminAccountActions', 'ocrSimulation']) {
      assert.equal(production[name], false, `production.${name}`);
    }
    assert.equal(capabilitiesFor('staging').browserRegistration, false, 'staging creates no account in the browser');
    assert.equal(capabilitiesFor('staging').ocrSimulation, false, 'development tools never in staging');
  });

  test('no environment has both registration paths', () => {
    for (const environment of Object.keys(EXPECTED)) {
      const { backendRegistration, browserRegistration } = capabilitiesFor(environment);
      assert.ok(!(backendRegistration && browserRegistration), environment);
    }
  });

  test('missing, unknown and invalid environments get no capability (no fallback)', () => {
    for (const environment of INVALID_ENVIRONMENTS) {
      const capabilities = capabilitiesFor(environment);
      assert.equal(capabilities, NO_CAPABILITIES, String(environment));
      assert.ok(Object.values(capabilities).every((value) => value === false));
    }
    assert.equal(capabilitiesFor(), NO_CAPABILITIES);
  });
});

describe('capabilitiesFor: immutability', () => {
  test('every result and NO_CAPABILITIES are frozen, and so is the list of names', () => {
    for (const environment of [...Object.keys(EXPECTED), ...INVALID_ENVIRONMENTS]) {
      assert.ok(Object.isFrozen(capabilitiesFor(environment)), String(environment));
    }
    assert.ok(Object.isFrozen(NO_CAPABILITIES));
    assert.ok(Object.isFrozen(CAPABILITY_NAMES));
    assert.ok(Object.isFrozen(REGISTRATION_PLANS));
  });

  test('a result cannot be changed, and no attempted change affects later results', () => {
    for (const environment of ['production', 'unknown']) {
      const capabilities = capabilitiesFor(environment);
      assert.throws(() => { capabilities.studentSelfDeletion = true; }, TypeError);
      assert.throws(() => { capabilities.extra = true; }, TypeError);
      assert.throws(() => { delete capabilities.browserRegistration; }, TypeError);
      assert.equal(capabilitiesFor(environment).studentSelfDeletion, false);
    }
    assert.equal(capabilitiesFor('emulator').adminAccountActions, true);
  });
});

// ---------------------------------------------------------------------------------------------
describe('registrationPlan', () => {
  test('one plan per environment: backend (emulator, staging), none in production (M6-4 P0A)', () => {
    assert.equal(registrationPlan(capabilitiesFor('emulator')), REGISTRATION_PLANS.backend);
    assert.equal(registrationPlan(capabilitiesFor('production')), REGISTRATION_PLANS.unavailable);
    assert.equal(registrationPlan(capabilitiesFor('staging')), REGISTRATION_PLANS.backend);
    assert.equal(registrationPlan(NO_CAPABILITIES), REGISTRATION_PLANS.unavailable);
  });

  test('contradictory or malformed capabilities are unavailable, never a guess', () => {
    const malformed = [
      undefined, null, {}, [], 'backend', 1,
      { backendRegistration: true, browserRegistration: true },
      { backendRegistration: 'true' }, { browserRegistration: 'true' },
      { backendRegistration: 1 }, { browserRegistration: 1 },
      { backendRegistration: true, browserRegistration: 'false' },
      { browserRegistration: true, backendRegistration: 'false' },
      { backendRegistration: true }, { browserRegistration: true },
      { backendRegistration: true, browserRegistration: undefined },
      { backendRegistration: true, browserRegistration: null },
      { backendRegistration: false, browserRegistration: false },
    ];
    for (const capabilities of malformed) {
      assert.equal(registrationPlan(capabilities), REGISTRATION_PLANS.unavailable, JSON.stringify(capabilities));
    }
  });

  test('the plans and the unavailable message are fixed', () => {
    assert.deepEqual({ ...REGISTRATION_PLANS }, { backend: 'backend', browser: 'browser', unavailable: 'unavailable' });
    assert.equal(REGISTRATION_UNAVAILABLE_MESSAGE,
      'New account registration is temporarily unavailable. Existing accounts can still sign in.');
  });
});

describe('shouldProbeAccountAccess', () => {
  test('emulator, staging and (M6-4 P0A) production students are probed, never administrators', () => {
    for (const environment of ['emulator', 'staging', 'production']) {
      assert.equal(shouldProbeAccountAccess(capabilitiesFor(environment), false), true);
      assert.equal(shouldProbeAccountAccess(capabilitiesFor(environment), true), false);
    }
  });

  test('invalid environments never probe', () => {
    for (const environment of ['unknown', null]) {
      for (const isAdmin of [false, true, undefined]) {
        assert.equal(shouldProbeAccountAccess(capabilitiesFor(environment), isAdmin), false, `${environment}/${isAdmin}`);
      }
    }
  });

  test('malformed capabilities never probe', () => {
    for (const capabilities of [undefined, null, {}, { loginAccessProbe: 'true' }, { loginAccessProbe: 1 }]) {
      assert.equal(shouldProbeAccountAccess(capabilities, false), false);
    }
  });
});

describe('canRequestSelfDeletion', () => {
  test('the emulator and staging environments offer student self-deletion (the backend decides)', () => {
    assert.equal(canRequestSelfDeletion(capabilitiesFor('emulator')), true);
    assert.equal(canRequestSelfDeletion(capabilitiesFor('staging')), true);
    for (const environment of ['production', 'unknown', null, undefined]) {
      assert.equal(canRequestSelfDeletion(capabilitiesFor(environment)), false, String(environment));
    }
  });

  test('malformed capabilities never allow it', () => {
    for (const capabilities of [undefined, null, {}, { studentSelfDeletion: 'true' }, { studentSelfDeletion: 1 }]) {
      assert.equal(canRequestSelfDeletion(capabilities), false);
    }
  });
});

// ---------------------------------------------------------------------------------------------
// Source checks: the pages use the capabilities, and refuse unsupported actions before any Firebase call.
// ---------------------------------------------------------------------------------------------
const srcDir = fileURLToPath(new URL('..', import.meta.url));
const read = (relative) => readFileSync(join(srcDir, relative), 'utf8');
// Code only: block comments (including JSX {/* */}) and whole-line // comments are removed.
const code = (source) => source.replace(/\/\*[\s\S]*?\*\//g, '').replace(/^\s*\/\/.*$/gm, '');

const sourceFiles = () => {
  const files = [];
  const walk = (relative) => {
    for (const entry of readdirSync(join(srcDir, relative))) {
      const path = join(relative, entry);
      if (statSync(join(srcDir, path)).isDirectory()) walk(path);
      else if (/\.jsx?$/.test(entry) && !entry.endsWith('.test.js')) files.push(path);
    }
  };
  walk('');
  return files;
};

// The body of `const <name> = async (e) => { ... };` up to the next blank-line-separated declaration.
const functionBody = (source, name) => {
  const start = source.indexOf(`const ${name} = async (e) => {`);
  assert.ok(start >= 0, `${name} not found`);
  return source.slice(start);
};

describe('source: the capability module is pure', () => {
  test('it imports only the environment names, and never Firebase, the network or environment variables', () => {
    const source = code(read(join('utils', 'environmentCapabilities.js')));
    const imports = [...source.matchAll(/\bfrom\s*['"]([^'"]+)['"]/g)].map(([, module]) => module);
    assert.deepEqual(imports, ['./firebaseEnvironment.js']);
    for (const forbidden of [/firebase\//, /\.\.\/firebase['"]/, /\bfetch\s*\(/, /import\.meta/, /\bimport\s*\(/, /apiClient/]) {
      assert.doesNotMatch(source, forbidden);
    }
  });

  test('the Firebase SDK setup does not depend on the capabilities', () => {
    assert.doesNotMatch(code(read(join('utils', 'firebaseEnvironment.js'))), /environmentCapabilities/);
    const firebaseSource = code(read('firebase.js'));
    assert.ok(firebaseSource.indexOf('initializeFirebaseClients(') < firebaseSource.indexOf('capabilitiesFor('),
      'capabilities are derived after Firebase has been set up');
  });
});

describe('source: firebase.js', () => {
  const firebaseSource = code(read('firebase.js'));

  test('derives the capabilities only from the validated environment', () => {
    assert.match(firebaseSource, /const capabilities = capabilitiesFor\(firebaseEnvironment\);/);
    assert.match(firebaseSource, /firebaseEnvironment, firebaseConfigError, firebaseErrorKind \} = firebaseModuleExports\(firebase\)/);
    assert.equal((firebaseSource.match(/capabilitiesFor\(/g) ?? []).length, 1);
  });

  test('exports the capabilities and no longer exports useEmulators', () => {
    assert.match(firebaseSource,
      /export \{ auth, db, capabilities, firebaseEnvironment, firebaseConfigError, firebaseErrorKind \};/);
    assert.doesNotMatch(firebaseSource, /\buseEmulators\b/);
  });
});

describe('source: pages', () => {
  test('no source file outside firebaseEnvironment.js uses useEmulators', () => {
    const offenders = sourceFiles()
      .filter((path) => path !== join('utils', 'firebaseEnvironment.js'))
      .filter((path) => /\buseEmulators\b/.test(code(read(path))));
    assert.deepEqual(offenders, []);
  });

  test('Register, Login and Profile read the capabilities from firebase.js', () => {
    for (const page of [join('pages', 'auth', 'Register.jsx'), join('pages', 'auth', 'Login.jsx'), join('pages', 'user', 'Profile.jsx')]) {
      assert.match(code(read(page)), /import \{ auth, db, capabilities \} from '\.\.\/\.\.\/firebase';/, page);
    }
  });

  test('Register: the plan decides; unavailable is refused first, and Firebase is reached only through the plan', () => {
    const source = code(read(join('pages', 'auth', 'Register.jsx')));
    assert.match(source, /const REGISTRATION_PLAN = registrationPlan\(capabilities\);/);
    assert.match(source, /disabled=\{REGISTRATION_UNAVAILABLE\}/);
    const handler = functionBody(source, 'handleRegister');
    const guard = handler.indexOf('if (REGISTRATION_UNAVAILABLE) {');
    assert.ok(guard >= 0, 'the handler refuses an unavailable plan');
    for (const later of ['password !== confirmPassword', 'passwordValidationMessage(password)', 'registerWithPlan(']) {
      assert.ok(handler.indexOf(later) > guard, `${later} only after the guard`);
    }
    // Firebase and the backend are reached only through the dependencies that registerWithPlan selects from.
    for (const call of ['createUserWithEmailAndPassword(', 'setDoc(', 'registerThroughBackend(API_BASE_URL']) {
      assert.equal(source.split(call).length - 1, 1, `${call} appears once`);
      assert.ok(source.indexOf(call) < source.indexOf('const Register = () =>'), `${call} only in REGISTRATION_DEPENDENCIES`);
    }
    assert.equal((handler.match(/registerWithPlan\(REGISTRATION_PLAN, /g) ?? []).length, 1);
  });

  test('Login: the access probe runs only through shouldProbeAccountAccess', () => {
    const source = code(read(join('pages', 'auth', 'Login.jsx')));
    const decision = source.indexOf('if (shouldProbeAccountAccess(capabilities, isAdmin)) {');
    assert.ok(decision >= 0);
    assert.equal((source.match(/(?<![A-Za-z])probeAccountAccess\(/g) ?? []).length, 1, 'exactly one probe call');
    assert.equal((source.match(/shouldProbeAccountAccess\(/g) ?? []).length, 1, 'exactly one probe decision');
    assert.ok(source.indexOf('await probeAccountAccess(') > decision, 'the probe runs only inside the decision');
  });

  test('Profile: self-deletion is checked first in the handler, before re-authentication or any request', () => {
    const source = code(read(join('pages', 'user', 'Profile.jsx')));
    assert.match(source, /const SELF_DELETION_AVAILABLE = canRequestSelfDeletion\(capabilities\);/);
    assert.match(source, /\{!SELF_DELETION_AVAILABLE \? \(/);
    const handler = functionBody(source, 'handleDeleteAccount');
    const firstStatement = handler.slice(handler.indexOf('{') + 1).trimStart();
    assert.ok(firstStatement.startsWith('if (!canRequestSelfDeletion(capabilities)) {'), 'the capability check is the first statement');
    const guard = handler.indexOf('if (!canRequestSelfDeletion(capabilities)) {');
    for (const later of ['reauthenticateWithCredential(', 'getIdToken(true)', 'requestOwnAccountDeletion(', 'signOut(auth)']) {
      assert.ok(handler.indexOf(later) > guard, `${later} only after the guard`);
    }
  });

  test('the admin-account-action capability is defined but not used by any page yet (Step 2c)', () => {
    // The name also belongs to the existing module utils/adminAccountActions.js: import paths
    // ('…/adminAccountActions') are not uses of the capability.
    const capabilityUse = /(?<![/\w])adminAccountActions\b/;
    const users = sourceFiles()
      .filter((path) => path !== join('utils', 'environmentCapabilities.js'))
      .filter((path) => capabilityUse.test(code(read(path))));
    assert.deepEqual(users, []);
  });
});
