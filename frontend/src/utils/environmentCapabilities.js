// frontend/src/utils/environmentCapabilities.js
//
// Account-management capabilities per frontend environment (M3D-0B.2 Step 2a).
//
// The validated environment (firebase.js -> firebaseEnvironment: 'emulator', 'staging', 'production', or
// null when Firebase is not available) decides which account-management behaviour the pages may offer.
// This is separate from the Firebase SDK's emulator connection, which firebaseEnvironment.js alone decides.
//
// These are UI decisions only, never authorization: nothing here is sent to the backend, and the backend's
// own gates (routes mounted only in emulator mode, require_local_emulator, require_admin,
// require_student_data_access) remain the authority. Step 2a does not establish agreement between the
// frontend and backend environments (M3D-0B.2 Step 2c).
//
// Pure module: no Firebase SDK, no firebase.js, no network, no environment variables.

import { EMULATOR_ENVIRONMENT, PRODUCTION_ENVIRONMENT, STAGING_ENVIRONMENT } from './firebaseEnvironment.js';

export const CAPABILITY_NAMES = Object.freeze([
  'backendRegistration',
  'browserRegistration',
  'loginAccessProbe',
  'studentSelfDeletion',
  'adminAccountActions',
  'ocrSimulation',
]);

// Missing, unknown or invalid environments.
export const NO_CAPABILITIES = Object.freeze({
  backendRegistration: false,
  browserRegistration: false,
  loginAccessProbe: false,
  studentSelfDeletion: false,
  adminAccountActions: false,
  ocrSimulation: false,
});

const CAPABILITIES_BY_ENVIRONMENT = Object.freeze({
  // Local emulators: the trusted backend registration, the login access probe, student self-deletion and the
  // Admin account actions (adminAccountActions is defined here but not used by any page until Step 2c).
  [EMULATOR_ENVIRONMENT]: Object.freeze({
    backendRegistration: true,
    browserRegistration: false,
    loginAccessProbe: true,
    studentSelfDeletion: true,
    adminAccountActions: true,
    // Student Batch 1: a fixed synthetic result-slip reading to exercise the OCR review flow (no provider, no image).
    ocrSimulation: true,
  }),
  // Staging (M5-2): the backend-managed account workflows, offered by the UI ONLY; the backend's staging capability
  // policy (backend/core/environment_policy.py, ROUTE2UNIKL_STAGING_CAPABILITIES) decides whether each route exists,
  // and answers 404 otherwise. Never browser registration (accounts are created by the backend with their
  // account-access record), never the OCR simulation (a development tool).
  [STAGING_ENVIRONMENT]: Object.freeze({
    backendRegistration: true,
    browserRegistration: false,
    loginAccessProbe: true,
    studentSelfDeletion: true,
    adminAccountActions: true,
    ocrSimulation: false,
  }),
  // Production (M6-4 P0A, FYP demonstration): NO registration path. Browser registration creates no account-access
  // record, so a new account could not use the backend or, under the hardened rules, create its profile; backend
  // registration (App Check, rate limits) is a separate future release. The login access probe reports a missing,
  // disabled or deleted account-access record at sign-in (the same probe as staging and the emulators).
  [PRODUCTION_ENVIRONMENT]: Object.freeze({
    backendRegistration: false,
    browserRegistration: false,
    loginAccessProbe: true,
    studentSelfDeletion: false,
    adminAccountActions: false,
    ocrSimulation: false,
  }),
});

/** The frozen capabilities of an exact environment name; anything else gets NO_CAPABILITIES (no fallback). */
export const capabilitiesFor = (environment) =>
  typeof environment === 'string' && Object.hasOwn(CAPABILITIES_BY_ENVIRONMENT, environment)
    ? CAPABILITIES_BY_ENVIRONMENT[environment]
    : NO_CAPABILITIES;

export const REGISTRATION_PLANS = Object.freeze({
  backend: 'backend',
  browser: 'browser',
  unavailable: 'unavailable',
});

export const REGISTRATION_UNAVAILABLE_MESSAGE =
  'New account registration is temporarily unavailable. Existing accounts can still sign in.';

/**
 * Exactly one registration path, or 'unavailable'. Both registration capabilities must be real booleans and
 * exactly one of them true; anything contradictory or malformed is 'unavailable'.
 */
export const registrationPlan = (capabilities) => {
  const backend = capabilities?.backendRegistration;
  const browser = capabilities?.browserRegistration;
  if (typeof backend !== 'boolean' || typeof browser !== 'boolean') return REGISTRATION_PLANS.unavailable;
  if (backend && !browser) return REGISTRATION_PLANS.backend;
  if (browser && !backend) return REGISTRATION_PLANS.browser;
  return REGISTRATION_PLANS.unavailable;
};

/** The login access probe runs only where it is a capability, and never for administrators. */
export const shouldProbeAccountAccess = (capabilities, isAdmin) =>
  capabilities?.loginAccessProbe === true && !isAdmin;

/** Student self-deletion may be offered (and attempted) only where it is a capability. */
export const canRequestSelfDeletion = (capabilities) => capabilities?.studentSelfDeletion === true;
