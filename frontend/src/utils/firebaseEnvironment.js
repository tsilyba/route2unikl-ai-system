// frontend/src/utils/firebaseEnvironment.js
//
// Explicit frontend Firebase environment (M3D-0B.1). VITE_ROUTE2UNIKL_ENV must be exactly
// 'emulator', 'staging' or 'production'. There is no default: a missing, empty or invalid value
// (including other capitalisation or surrounding spaces) is refused, Firebase is not initialised,
// and nothing falls back to another project.
//
// Why staging has its own variable names: Vite always loads `.env` and then lets `.env.[mode]`
// override it key by key, so a staging build inherits every production VITE_FIREBASE_* value that
// `.env.staging` forgets to override. Staging therefore never reads VITE_FIREBASE_*. It reads only
// VITE_STAGING_FIREBASE_*, requires every one of them, checks them against the intended project
// VITE_ROUTE2UNIKL_STAGING_PROJECT_ID, and refuses any value equal to a production value.
//
// Pure functions only (no browser, network or Firebase SDK import): firebase.js passes the
// variables one by one and the SDK functions, so tests can use synthetic values and mocks.

import {
  AUTH_EMULATOR_URL,
  EMULATOR_PROJECT_ID,
  FIRESTORE_EMULATOR_HOST,
  FIRESTORE_EMULATOR_PORT,
  emulatorFirebaseConfig,
} from './firebaseEmulator.js';

export const ENVIRONMENT_VARIABLE = 'VITE_ROUTE2UNIKL_ENV';
export const LEGACY_EMULATOR_FLAG = 'VITE_USE_FIREBASE_EMULATORS';
export const STAGING_PROJECT_VARIABLE = 'VITE_ROUTE2UNIKL_STAGING_PROJECT_ID';
// M6-3D: the PUBLIC reCAPTCHA Enterprise site key used by Firebase App Check in staging (optional at build time; without
// it backend registration and profile completion fail closed in the browser). Never a secret; never a debug token.
export const STAGING_APP_CHECK_SITE_KEY_VARIABLE = 'VITE_STAGING_APP_CHECK_SITE_KEY';
export const APP_CHECK_SITE_KEY_PATTERN = /^[A-Za-z0-9_-]{20,100}$/;
// M6-3F: LOCAL STAGING — the Vite dev server (never a build) against the REAL staging project, with the backend on a
// loopback address. Only the API address rule and App Check's debug provider change; everything else stays staging.
export const LOCAL_STAGING_VARIABLE = 'VITE_ROUTE2UNIKL_LOCAL_STAGING';
// An App Check DEBUG token registered in the staging project's console (a UUID), for local staging ONLY. It is a
// secret of the developer's machine: kept outside Git (a local untracked script), never in a build or a hosted site.
export const LOCAL_STAGING_DEBUG_TOKEN_VARIABLE = 'VITE_LOCAL_STAGING_APP_CHECK_DEBUG_TOKEN';
export const APP_CHECK_DEBUG_TOKEN_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
// M6-4 P0A: LOCAL PRODUCTION — the Vite dev server (never a build, never a hosted site) against the REAL production
// project with the backend on a loopback address (FYP demonstration). Only the API address rule changes.
export const LOCAL_PRODUCTION_VARIABLE = 'VITE_ROUTE2UNIKL_LOCAL_PRODUCTION';
export const PRODUCTION_APP_CHECK_SITE_KEY_VARIABLE = 'VITE_PRODUCTION_APP_CHECK_SITE_KEY';
export const LOCAL_PRODUCTION_DEBUG_TOKEN_VARIABLE = 'VITE_LOCAL_PRODUCTION_APP_CHECK_DEBUG_TOKEN';

export const EMULATOR_ENVIRONMENT = 'emulator';
export const STAGING_ENVIRONMENT = 'staging';
export const PRODUCTION_ENVIRONMENT = 'production';
export const ENVIRONMENTS = Object.freeze([EMULATOR_ENVIRONMENT, STAGING_ENVIRONMENT, PRODUCTION_ENVIRONMENT]);

export const PRODUCTION_PROJECT_ID = 'route2unikl';

const CONFIG_FIELDS = [
  ['apiKey', 'API_KEY'],
  ['authDomain', 'AUTH_DOMAIN'],
  ['projectId', 'PROJECT_ID'],
  ['storageBucket', 'STORAGE_BUCKET'],
  ['messagingSenderId', 'MESSAGING_SENDER_ID'],
  ['appId', 'APP_ID'],
];

const variablesWithPrefix = (prefix) =>
  Object.freeze(Object.fromEntries(CONFIG_FIELDS.map(([field, suffix]) => [field, `${prefix}${suffix}`])));

export const PRODUCTION_CONFIG_VARIABLES = variablesWithPrefix('VITE_FIREBASE_');
export const STAGING_CONFIG_VARIABLES = variablesWithPrefix('VITE_STAGING_FIREBASE_');

// Variables that belong to staging only; emulator and production modes refuse them.
export const STAGING_ONLY_VARIABLES = Object.freeze([
  STAGING_PROJECT_VARIABLE,
  ...Object.values(STAGING_CONFIG_VARIABLES),
]);

// Optional staging variables (M6-3D); emulator and production modes refuse them like the required ones.
export const STAGING_OPTIONAL_VARIABLES = Object.freeze([
  STAGING_APP_CHECK_SITE_KEY_VARIABLE, LOCAL_STAGING_VARIABLE, LOCAL_STAGING_DEBUG_TOKEN_VARIABLE,
]);

// Optional production variables (M6-4 P0A + App Check); emulator and staging modes refuse them.
export const PRODUCTION_OPTIONAL_VARIABLES = Object.freeze([
  LOCAL_PRODUCTION_VARIABLE,
  PRODUCTION_APP_CHECK_SITE_KEY_VARIABLE,
  LOCAL_PRODUCTION_DEBUG_TOKEN_VARIABLE,
]);

/** True for a local production configuration in the dev server (validated by resolveFirebaseEnvironment). */
export const isLocalProduction = (env) => env?.[ENVIRONMENT_VARIABLE] === PRODUCTION_ENVIRONMENT
  && env?.[LOCAL_PRODUCTION_VARIABLE] === 'true' && env?.DEV === true;

/** True for a local staging configuration in the dev server (validated by resolveFirebaseEnvironment). */
export const isLocalStaging = (env) => env?.[ENVIRONMENT_VARIABLE] === STAGING_ENVIRONMENT
  && env?.[LOCAL_STAGING_VARIABLE] === 'true' && env?.DEV === true;

// Every variable firebase.js must pass, by name (a build inlines only the names it reads).
export const ENVIRONMENT_VARIABLE_NAMES = Object.freeze([
  'DEV',
  ENVIRONMENT_VARIABLE,
  LEGACY_EMULATOR_FLAG,
  ...Object.values(PRODUCTION_CONFIG_VARIABLES),
  ...STAGING_ONLY_VARIABLES,
  ...STAGING_OPTIONAL_VARIABLES,
  ...PRODUCTION_OPTIONAL_VARIABLES,
]);

// Firebase / Google Cloud project ID shape (same rule as the backend's core/firebase.py).
const PROJECT_ID_PATTERN = /^[a-z][a-z0-9-]{4,28}[a-z0-9]$/;
const SENDER_ID_PATTERN = /^[0-9]+$/;
const WEB_APP_ID_PATTERN = /^1:([0-9]+):web:[0-9a-f]+$/;

export class FirebaseEnvironmentError extends Error {
  constructor(message) {
    super(message);
    this.name = 'FirebaseEnvironmentError';
  }
}

// Messages name variables, never their values.
const fail = (message) => {
  throw new FirebaseEnvironmentError(message);
};

const requireValue = (env, name, environment) => {
  const value = env[name];
  if (typeof value !== 'string' || value === '') {
    fail(`${name} must be set for ${environment} mode.`);
  }
  if (value !== value.trim()) {
    fail(`${name} must not start or end with whitespace.`);
  }
  return value;
};

const refuseVariables = (env, names, environment) => {
  const present = names.filter((name) => env[name] !== undefined);
  if (present.length > 0) {
    fail(`${present.join(', ')} must not be set in ${environment} mode.`);
  }
};

const refuseLegacyFlag = (env, environment) => {
  if (env[LEGACY_EMULATOR_FLAG] !== undefined) {
    fail(`${LEGACY_EMULATOR_FLAG} contradicts ${ENVIRONMENT_VARIABLE}=${environment}: unset it.`);
  }
};

const checkStagingProjectId = (projectId, name) => {
  if (projectId === PRODUCTION_PROJECT_ID) {
    fail(`${name} must not be the production project in staging mode.`);
  }
  if (projectId.startsWith('demo-')) {
    fail(`${name} must not be a demo- (emulator) project in staging mode.`);
  }
  if (!PROJECT_ID_PATTERN.test(projectId)) {
    fail(`${name} is not a valid Firebase project ID.`);
  }
};

// Every value of one web configuration must belong to the same project (M6-2 completion: applied to production as
// well as staging): the project's own auth domain and bucket, and a web app ID of the same project number. A
// configuration assembled from two projects (mixed or mismatched) is refused before Firebase is initialised.
const checkProjectConsistency = (config, id, names, environment) => {
  if (![`${id}.firebaseapp.com`, `${id}.web.app`].includes(config.authDomain)) {
    fail(`${names.authDomain} must be the ${environment} project's own domain (<project>.firebaseapp.com or <project>.web.app).`);
  }
  if (![`${id}.firebasestorage.app`, `${id}.appspot.com`].includes(config.storageBucket)) {
    fail(`${names.storageBucket} must be the ${environment} project's own bucket (<project>.firebasestorage.app or <project>.appspot.com).`);
  }
  if (!SENDER_ID_PATTERN.test(config.messagingSenderId)) {
    fail(`${names.messagingSenderId} must be the ${environment} project number.`);
  }
  const appId = WEB_APP_ID_PATTERN.exec(config.appId);
  if (!appId || appId[1] !== config.messagingSenderId) {
    fail(`${names.appId} must be a web app ID of the same project as ${names.messagingSenderId}.`);
  }
};

const resolveEmulator = (env) => {
  // Emulator mode exists only in the Vite dev server; a build never uses it and never falls back.
  if (env.DEV !== true) {
    fail(`${ENVIRONMENT_VARIABLE}=emulator is available only in the Vite dev server (npm run dev), never in a build.`);
  }
  const flag = env[LEGACY_EMULATOR_FLAG];
  if (flag !== undefined && flag !== 'true') {
    fail(`${LEGACY_EMULATOR_FLAG} contradicts ${ENVIRONMENT_VARIABLE}=emulator: unset it or set it to exactly 'true'.`);
  }
  refuseVariables(env, [...STAGING_ONLY_VARIABLES, ...STAGING_OPTIONAL_VARIABLES, ...PRODUCTION_OPTIONAL_VARIABLES],
    EMULATOR_ENVIRONMENT);

  // Fixed demo configuration: no production or staging value is ever read in emulator mode.
  const config = emulatorFirebaseConfig();
  if (config.projectId !== EMULATOR_PROJECT_ID || !config.projectId.startsWith('demo-')) {
    fail('The emulator configuration must use the demo- emulator project.');
  }
  return {
    environment: EMULATOR_ENVIRONMENT,
    useEmulators: true,
    projectId: config.projectId,
    config,
    emulators: Object.freeze({
      authUrl: AUTH_EMULATOR_URL,
      firestoreHost: FIRESTORE_EMULATOR_HOST,
      firestorePort: FIRESTORE_EMULATOR_PORT,
    }),
  };
};

const resolveStaging = (env) => {
  refuseLegacyFlag(env, STAGING_ENVIRONMENT);
  refuseVariables(env, PRODUCTION_OPTIONAL_VARIABLES, STAGING_ENVIRONMENT);

  const intendedProjectId = requireValue(env, STAGING_PROJECT_VARIABLE, STAGING_ENVIRONMENT);
  checkStagingProjectId(intendedProjectId, STAGING_PROJECT_VARIABLE);

  // Only VITE_STAGING_FIREBASE_* is read: a missing value is an error, never a production fallback.
  const config = {};
  for (const [field, name] of Object.entries(STAGING_CONFIG_VARIABLES)) {
    config[field] = requireValue(env, name, STAGING_ENVIRONMENT);
  }

  // The effective initialisation configuration must target the intended staging project.
  checkStagingProjectId(config.projectId, STAGING_CONFIG_VARIABLES.projectId);
  if (config.projectId !== intendedProjectId) {
    fail(`${STAGING_CONFIG_VARIABLES.projectId} must equal ${STAGING_PROJECT_VARIABLE}.`);
  }
  const id = intendedProjectId;
  checkProjectConsistency(config, id, STAGING_CONFIG_VARIABLES, STAGING_ENVIRONMENT);

  // Mixed configuration: no staging value may repeat a production value (copied or inherited).
  const productionValues = new Set(
    Object.values(PRODUCTION_CONFIG_VARIABLES)
      .map((name) => env[name])
      .filter((value) => typeof value === 'string' && value !== ''),
  );
  for (const [field, name] of Object.entries(STAGING_CONFIG_VARIABLES)) {
    if (productionValues.has(config[field])) {
      fail(`${name} repeats a production configuration value: staging must not reuse the production configuration.`);
    }
  }

  // Optional App Check site key (public): well-formed when present, and never a production value.
  const siteKey = env[STAGING_APP_CHECK_SITE_KEY_VARIABLE];
  if (siteKey !== undefined) {
    if (typeof siteKey !== 'string' || !APP_CHECK_SITE_KEY_PATTERN.test(siteKey)) {
      fail(`${STAGING_APP_CHECK_SITE_KEY_VARIABLE} must be a reCAPTCHA Enterprise site key (20 to 100 letters, digits, '-' or '_').`);
    }
    if (productionValues.has(siteKey)) {
      fail(`${STAGING_APP_CHECK_SITE_KEY_VARIABLE} repeats a production configuration value.`);
    }
  }

  // M6-3F local staging: dev server only; the debug token only with it.
  const local = env[LOCAL_STAGING_VARIABLE];
  if (local !== undefined) {
    if (local !== 'true') fail(`${LOCAL_STAGING_VARIABLE} must be exactly 'true' when set.`);
    if (env.DEV !== true) {
      fail(`${LOCAL_STAGING_VARIABLE} is available only in the Vite dev server, never in a build or a hosted site.`);
    }
  }
  const debugToken = env[LOCAL_STAGING_DEBUG_TOKEN_VARIABLE];
  if (debugToken !== undefined) {
    if (local !== 'true') fail(`${LOCAL_STAGING_DEBUG_TOKEN_VARIABLE} is allowed only with ${LOCAL_STAGING_VARIABLE}=true.`);
    if (typeof debugToken !== 'string' || !APP_CHECK_DEBUG_TOKEN_PATTERN.test(debugToken)) {
      fail(`${LOCAL_STAGING_DEBUG_TOKEN_VARIABLE} must be an App Check debug token (a UUID).`);
    }
  }

  return { environment: STAGING_ENVIRONMENT, useEmulators: false, projectId: id, config, emulators: null };
};

const resolveProduction = (env) => {
  refuseLegacyFlag(env, PRODUCTION_ENVIRONMENT);
  refuseVariables(env, [...STAGING_ONLY_VARIABLES, ...STAGING_OPTIONAL_VARIABLES], PRODUCTION_ENVIRONMENT);

  const config = {};
  for (const [field, name] of Object.entries(PRODUCTION_CONFIG_VARIABLES)) {
    config[field] = requireValue(env, name, PRODUCTION_ENVIRONMENT);
  }
  if (config.projectId !== PRODUCTION_PROJECT_ID) {
    fail(`${PRODUCTION_CONFIG_VARIABLES.projectId} must be the production project '${PRODUCTION_PROJECT_ID}' in production mode.`);
  }
  checkProjectConsistency(config, PRODUCTION_PROJECT_ID, PRODUCTION_CONFIG_VARIABLES, PRODUCTION_ENVIRONMENT);
  // M6-4 P0A local production: dev server only (a build or hosted site refuses it).
  const local = env[LOCAL_PRODUCTION_VARIABLE];
  if (local !== undefined) {
    if (local !== 'true') fail(`${LOCAL_PRODUCTION_VARIABLE} must be exactly 'true' when set.`);
    if (env.DEV !== true) {
      fail(`${LOCAL_PRODUCTION_VARIABLE} is available only in the Vite dev server, never in a build or a hosted site.`);
    }
  }
  return { environment: PRODUCTION_ENVIRONMENT, useEmulators: false, projectId: PRODUCTION_PROJECT_ID, config, emulators: null };
};

// Validates the environment and returns a frozen description of it, or throws
// FirebaseEnvironmentError. Reads nothing but the named variables in `env`.
export const resolveFirebaseEnvironment = (env) => {
  if (env === null || typeof env !== 'object') {
    fail('The frontend environment is unavailable.');
  }
  const environment = env[ENVIRONMENT_VARIABLE];
  if (environment === undefined || environment === '') {
    fail(`${ENVIRONMENT_VARIABLE} must be set explicitly to 'emulator', 'staging' or 'production'.`);
  }
  if (!ENVIRONMENTS.includes(environment)) {
    fail(`${ENVIRONMENT_VARIABLE} must be exactly 'emulator', 'staging' or 'production'.`);
  }
  const resolvers = {
    [EMULATOR_ENVIRONMENT]: resolveEmulator,
    [STAGING_ENVIRONMENT]: resolveStaging,
    [PRODUCTION_ENVIRONMENT]: resolveProduction,
  };
  const resolved = resolvers[environment](env);
  return Object.freeze({ ...resolved, config: Object.freeze({ ...resolved.config }) });
};

// Why Firebase is not available: the environment was refused before the SDK was called
// ('configuration'), or an SDK step failed after validation passed ('initialization').
export const CONFIGURATION_FAILURE = 'configuration';
export const INITIALIZATION_FAILURE = 'initialization';

// SDK failures (M3D-0B.1, L-A). Only these fixed messages are shown: the SDK's own error text,
// which may quote configuration values, is never copied, logged or attached as a cause.
export const INITIALIZATION_FAILED_MESSAGE =
  'Firebase could not be initialised for the selected environment. The app was stopped and does not fall back to another Firebase project.';
export const PROJECT_MISMATCH_MESSAGE =
  'Firebase was initialised with a different project than the selected environment requires.';

export class FirebaseInitializationError extends Error {
  constructor(message) {
    super(message);
    this.name = 'FirebaseInitializationError';
  }
}

const notInitialised = (error, reason) =>
  Object.freeze({ ok: false, reason, error, environment: null, app: null, auth: null, db: null, useEmulators: false });

// Best effort: delete a partially initialised app so that its clients stop. Never awaited, never
// retried, and its own failure is ignored; the app is already unreachable through firebase.js.
const discardApp = (sdk, app) => {
  if (!app || typeof sdk.deleteApp !== 'function') {
    return;
  }
  try {
    Promise.resolve(sdk.deleteApp(app)).catch(() => {});
  } catch {
    // Ignored: nothing else can be done safely, and the failure result is returned anyway.
  }
};

// Validates first; only a valid environment reaches the Firebase SDK. `sdk` provides initializeApp,
// deleteApp, getAuth, getFirestore, connectAuthEmulator and connectFirestoreEmulator (mocked in tests).
// Any failure returns { ok: false } with no app, no Auth and no Firestore client: a configuration
// failure before the SDK is called, or an SDK failure at any step afterwards. There is exactly one
// initializeApp call, with the validated configuration, and never a retry or another project.
export const initializeFirebaseClients = (env, sdk) => {
  let environment;
  try {
    environment = resolveFirebaseEnvironment(env);
  } catch (error) {
    if (error instanceof FirebaseEnvironmentError) {
      return notInitialised(error, CONFIGURATION_FAILURE);
    }
    throw error;
  }

  let app = null;
  try {
    app = sdk.initializeApp({ ...environment.config });
    // Re-check the effective project before any client (and so any network request) exists.
    if (app?.options?.projectId !== environment.projectId) {
      discardApp(sdk, app);
      return notInitialised(new FirebaseInitializationError(PROJECT_MISMATCH_MESSAGE), INITIALIZATION_FAILURE);
    }

    const auth = sdk.getAuth(app);
    const db = sdk.getFirestore(app);
    if (!auth || !db) {
      throw new FirebaseInitializationError(INITIALIZATION_FAILED_MESSAGE);
    }
    // Connect to the emulators before anything uses the clients. The Firebase SDK then shows its
    // "Running in emulator mode" banner, a visible sign that no real project is in use.
    if (environment.useEmulators) {
      sdk.connectAuthEmulator(auth, environment.emulators.authUrl);
      sdk.connectFirestoreEmulator(db, environment.emulators.firestoreHost, environment.emulators.firestorePort);
    }
    return Object.freeze({
      ok: true, reason: null, error: null, environment, app, auth, db, useEmulators: environment.useEmulators,
    });
  } catch {
    // A partial initialisation is a failure: no client is returned, whatever was created.
    discardApp(sdk, app);
    return notInitialised(new FirebaseInitializationError(INITIALIZATION_FAILED_MESSAGE), INITIALIZATION_FAILURE);
  }
};

const isOwnError = (error) => error instanceof FirebaseEnvironmentError || error instanceof FirebaseInitializationError;

// What firebase.js exports. Anything but a complete success exports no client and an error message,
// so main.jsx renders only the error page; a message is taken only from this module's own errors.
export const firebaseModuleExports = (result) => {
  if (result?.ok === true && result.auth && result.db && result.environment) {
    return Object.freeze({
      auth: result.auth,
      db: result.db,
      useEmulators: result.useEmulators === true,
      firebaseEnvironment: result.environment.environment,
      firebaseConfigError: null,
      firebaseErrorKind: null,
    });
  }
  const kind = result?.reason === CONFIGURATION_FAILURE && result.error instanceof FirebaseEnvironmentError
    ? CONFIGURATION_FAILURE
    : INITIALIZATION_FAILURE;
  return Object.freeze({
    auth: null,
    db: null,
    useEmulators: false,
    firebaseEnvironment: null,
    firebaseConfigError: isOwnError(result?.error) && result.error.message ? result.error.message : INITIALIZATION_FAILED_MESSAGE,
    firebaseErrorKind: kind,
  });
};
