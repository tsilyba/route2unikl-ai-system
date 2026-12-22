// frontend/src/utils/browserEnvironment.js
//
// Strict per-environment isolation of the browser configuration (M6-2 completion).
//
// Problem it solves: Vite loads frontend/.env in EVERY mode and, by default, hands every VITE_* variable to the
// browser (the dev server delivers all of them; a build inlines each one the code reads). frontend/.env holds the
// production web configuration, so a staging build used to carry the production values (read for the "staging must
// not repeat production" check) and the emulator dev server delivered them too.
//
// The rule now: vite.config.js sets Vite's envPrefix to BROWSER_ENV_PREFIX, which no variable uses, so Vite exposes
// NOTHING automatically. It then calls selectBrowserEnvironment() IN NODE with the complete environment (.env files and
// the terminal), where the full cross-environment validation runs (selector, missing values, mixed or mismatched
// project, foreign variables refused, staging values repeating production ones). Only the variables of the ONE
// selected environment are handed to the browser, through the single compile-time constant BROWSER_ENV_GLOBAL:
//
//   emulator    the selector, the legacy emulator flag, the optional loopback API address (no Firebase value at all:
//               the emulator configuration is fixed in firebaseEmulator.js)
//   staging     the selector, the API address, VITE_ROUTE2UNIKL_STAGING_PROJECT_ID, VITE_STAGING_FIREBASE_* and the
//               optional public App Check site key VITE_STAGING_APP_CHECK_SITE_KEY (M6-3D) only
//   production  the selector, the API address and VITE_FIREBASE_* only
//
// A staging bundle therefore cannot contain a production value and a production bundle cannot contain a staging or
// emulator value. The browser validates what it receives again (firebase.js); it never trusts this step alone.
// A refused configuration fails the build; in the dev server it exposes no variable and only the reason (variable
// names, never values), so the browser shows the "Route2UniKL cannot start" page as before.
//
// Pure module (no Vite, browser, Firebase SDK or network): vite.config.js and the tests import it.

import {
  ENVIRONMENT_VARIABLE,
  EMULATOR_ENVIRONMENT,
  FirebaseEnvironmentError,
  LEGACY_EMULATOR_FLAG,
  PRODUCTION_CONFIG_VARIABLES,
  PRODUCTION_ENVIRONMENT,
  PRODUCTION_OPTIONAL_VARIABLES,
  STAGING_CONFIG_VARIABLES,
  STAGING_ENVIRONMENT,
  STAGING_OPTIONAL_VARIABLES,
  STAGING_PROJECT_VARIABLE,
  resolveFirebaseEnvironment,
} from './firebaseEnvironment.js';
import { API_BASE_URL_VARIABLE, resolveApiBaseUrl } from './apiBaseUrl.js';

// Vite's envPrefix. Deliberately matches no variable: import.meta.env then holds only Vite's built-ins (MODE, DEV,
// PROD, BASE_URL, SSR). Must not be empty (Vite refuses an empty prefix).
export const BROWSER_ENV_PREFIX = 'ROUTE2UNIKL_NEVER_EXPOSED_';
// The compile-time constant (Vite `define`) that carries the selected environment's variables, and the reason when
// the configuration was refused (dev server only; a build stops instead).
export const BROWSER_ENV_GLOBAL = '__ROUTE2UNIKL_BROWSER_ENV__';
export const BROWSER_ENV_ERROR_GLOBAL = '__ROUTE2UNIKL_BROWSER_ENV_ERROR__';
// Where Node reads the complete environment from (loadEnv prefix): every VITE_* variable, for validation only.
export const SOURCE_ENV_PREFIX = 'VITE_';

export const EXPOSED_VARIABLES = Object.freeze({
  [EMULATOR_ENVIRONMENT]: Object.freeze([ENVIRONMENT_VARIABLE, LEGACY_EMULATOR_FLAG, API_BASE_URL_VARIABLE]),
  [STAGING_ENVIRONMENT]: Object.freeze([
    ENVIRONMENT_VARIABLE, API_BASE_URL_VARIABLE, STAGING_PROJECT_VARIABLE, ...Object.values(STAGING_CONFIG_VARIABLES),
    ...STAGING_OPTIONAL_VARIABLES,
  ]),
  [PRODUCTION_ENVIRONMENT]: Object.freeze([
    ENVIRONMENT_VARIABLE, API_BASE_URL_VARIABLE, ...Object.values(PRODUCTION_CONFIG_VARIABLES),
    ...PRODUCTION_OPTIONAL_VARIABLES,
  ]),
});

/**
 * Validate the complete environment `env` (every VITE_* variable, as Node sees it) and select what the browser gets.
 * `dev` is true only for the Vite dev server. Returns a frozen { environment, variables, error }: on success the
 * selected environment's variables (only those that are set) and error null; on a refused configuration no variable
 * and the reason (variable names only). Any other error is a programming error and is thrown.
 */
export const selectBrowserEnvironment = (env, { dev }) => {
  const source = { ...(env ?? {}), DEV: dev === true };
  try {
    const resolved = resolveFirebaseEnvironment(source);
    resolveApiBaseUrl(source);
    const variables = {};
    for (const name of EXPOSED_VARIABLES[resolved.environment]) {
      if (typeof source[name] === 'string') variables[name] = source[name];
    }
    return Object.freeze({ environment: resolved.environment, variables: Object.freeze(variables), error: null });
  } catch (error) {
    if (!(error instanceof FirebaseEnvironmentError)) throw error;
    return Object.freeze({ environment: null, variables: Object.freeze({}), error: error.message });
  }
};

/** The Vite `define` entries for a selection (JSON source text, as Vite requires). */
export const browserEnvironmentDefines = (selection) => ({
  [BROWSER_ENV_GLOBAL]: JSON.stringify(selection.variables),
  [BROWSER_ENV_ERROR_GLOBAL]: JSON.stringify(selection.error),
});
