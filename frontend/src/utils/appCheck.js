// frontend/src/utils/appCheck.js
//
// Firebase App Check for the backend registration and profile completion requests (M6-3D).
//
// The backend (core/registration_protection.py) requires a valid App Check token in the X-Firebase-AppCheck header for
// POST /api/account/register and /api/account/complete-profile outside the local emulator. This module:
//   - decides per validated environment whether a token is REQUIRED: emulator no (the backend's emulator mode needs
//     none, and no App Check code runs); staging yes (reCAPTCHA Enterprise with the public site key
//     VITE_STAGING_APP_CHECK_SITE_KEY); production yes, with NO key configured yet (production registration stays on
//     its existing path; a backend registration there fails closed until a production key is introduced deliberately);
//   - initialises App Check LAZILY, on the first request that needs a token (the reCAPTCHA script is not loaded on any
//     other page or workflow), with automatic token refresh OFF (no background assessments);
//   - uses the App Check DEBUG provider only in LOCAL STAGING (M6-3F: the Vite dev server against the real staging
//     project, where reCAPTCHA cannot attest localhost), with a debug token registered in the staging console; never in
//     a build, hosted staging or production (those configurations cannot carry the token: firebaseEnvironment.js);
//   - never sends a request without a token where one is required.
//
// Pure module: the Firebase app and the App Check SDK are injected (appCheckClient.js passes them; tests pass mocks).

import {
  APP_CHECK_DEBUG_TOKEN_PATTERN,
  APP_CHECK_SITE_KEY_PATTERN,
  EMULATOR_ENVIRONMENT,
  LOCAL_PRODUCTION_DEBUG_TOKEN_VARIABLE,
  LOCAL_STAGING_DEBUG_TOKEN_VARIABLE,
  PRODUCTION_APP_CHECK_SITE_KEY_VARIABLE,
  PRODUCTION_ENVIRONMENT,
  STAGING_APP_CHECK_SITE_KEY_VARIABLE,
  STAGING_ENVIRONMENT,
  isLocalProduction,
  isLocalStaging,
} from './firebaseEnvironment.js';

// The header the backend reads (core/registration_protection.py APP_CHECK_HEADER).
export const APP_CHECK_HEADER = 'X-Firebase-AppCheck';

export class AppCheckUnavailableError extends Error {
  constructor(message) {
    super(message);
    this.name = 'AppCheckUnavailableError';
  }
}

/** { required, siteKey, debugToken } for a validated environment (`env`: the browser variables; `environment`: its name). */
export const appCheckSettings = (env, environment) => {
  if (environment === EMULATOR_ENVIRONMENT) return Object.freeze({ required: false, siteKey: null, debugToken: null });
  if (environment === STAGING_ENVIRONMENT) {
    const key = env?.[STAGING_APP_CHECK_SITE_KEY_VARIABLE];
    const siteKey = typeof key === 'string' && APP_CHECK_SITE_KEY_PATTERN.test(key) ? key : null;
    const token = env?.[LOCAL_STAGING_DEBUG_TOKEN_VARIABLE];
    const debugToken = isLocalStaging(env) && typeof token === 'string' && APP_CHECK_DEBUG_TOKEN_PATTERN.test(token)
      ? token : null;
    return Object.freeze({ required: true, siteKey, debugToken });
  }
  if (environment === PRODUCTION_ENVIRONMENT) {
    const key = env?.[PRODUCTION_APP_CHECK_SITE_KEY_VARIABLE];
    const siteKey = typeof key === 'string' && APP_CHECK_SITE_KEY_PATTERN.test(key) ? key : null;
    const token = env?.[LOCAL_PRODUCTION_DEBUG_TOKEN_VARIABLE];
    const debugToken = isLocalProduction(env) && typeof token === 'string' && APP_CHECK_DEBUG_TOKEN_PATTERN.test(token)
      ? token : null;
    return Object.freeze({ required: true, siteKey, debugToken });
  }
  // No valid environment: a token is required and none can be obtained (fail closed).
  return Object.freeze({ required: true, siteKey: null, debugToken: null });
};

/**
 * An async function returning an App Check token, or null when no token is required. The function rejects with
 * AppCheckUnavailableError (fixed words; never the SDK's message) when no token can be obtained.
 *   deps.currentApp() -> the initialised Firebase app, or null
 *   deps.loadSdk()  -> Promise of the App Check SDK module { initializeAppCheck, ReCaptchaEnterpriseProvider, getToken }
 */
export const createAppCheckTokenSource = (settings, { currentApp, loadSdk } = {}) => {
  if (!settings?.required) return null;
  let instance = null;
  return async () => {
    const app = typeof currentApp === 'function' ? currentApp() : null;
    if (!settings.siteKey || !app || typeof loadSdk !== 'function') {
      throw new AppCheckUnavailableError('App Check is not configured for this environment.');
    }
    try {
      const sdk = await loadSdk();
      if (!instance && settings.debugToken) {
        // Local staging only (appCheckSettings): the SDK exchanges this registered debug token for an App Check token.
        globalThis.FIREBASE_APPCHECK_DEBUG_TOKEN = settings.debugToken;
      }
      if (!instance) {
        instance = sdk.initializeAppCheck(app, {
          provider: new sdk.ReCaptchaEnterpriseProvider(settings.siteKey),
          isTokenAutoRefreshEnabled: false,
        });
      }
      const result = await sdk.getToken(instance, false);
      if (typeof result?.token !== 'string' || result.token === '') throw new Error('empty token');
      return result.token;
    } catch {
      throw new AppCheckUnavailableError('An App Check token could not be obtained.');
    }
  };
};

/** Headers carrying an App Check token from `getToken` (async; resolves to a string), or {} (never throws). */
export const appCheckHeaders = async (getToken) => {
  if (typeof getToken !== 'function') return {};
  try {
    const token = await getToken();
    return typeof token === 'string' && token ? { [APP_CHECK_HEADER]: token } : {};
  } catch {
    return {};
  }
};

/**
 * The headers for a protected request: {} when no token is required, the token header when one is obtained, or null
 * when a token is required but cannot be obtained (the caller must then NOT send the request).
 */
export const protectedRequestHeaders = async (appCheck) => {
  if (!appCheck?.required) return {};
  const headers = await appCheckHeaders(appCheck.getToken);
  return headers[APP_CHECK_HEADER] ? headers : null;
};
