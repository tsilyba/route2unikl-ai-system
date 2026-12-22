// frontend/src/utils/apiBaseUrl.js
//
// The Route2UniKL backend address per frontend environment (M5-2). Read from VITE_ROUTE2UNIKL_API_BASE_URL and
// validated BEFORE Firebase is initialised (firebase.js): an invalid value is a configuration failure, so the browser
// shows the "Route2UniKL cannot start" page and nothing is requested from any server.
//
//   emulator    optional; default http://localhost:8000 (the local workflow). When set: http(s) on a loopback host
//               with an explicit port.
//   staging,    REQUIRED: https://<public host>[:port], an exact origin (no path, query, fragment or credentials, no
//   production  trailing slash, never a loopback host). There is no default and no fallback to another environment.
//   local       (M6-3F; staging + VITE_ROUTE2UNIKL_LOCAL_STAGING=true, dev server only) REQUIRED: a loopback origin with a
//   staging     port, e.g. http://127.0.0.1:8001 (the local staging backend).
//   local       (M6-4 P0A; production + VITE_ROUTE2UNIKL_LOCAL_PRODUCTION=true, dev server only) REQUIRED: a loopback
//   production  origin with a port, e.g. http://127.0.0.1:8002 (the local production backend).
//
// The value is public (it is the API address the browser calls), never a secret. Messages name the variable only.
// Pure module: no Firebase SDK, no network.

import {
  EMULATOR_ENVIRONMENT,
  ENVIRONMENT_VARIABLE,
  ENVIRONMENTS,
  FirebaseEnvironmentError,
  isLocalProduction,
  isLocalStaging,
} from './firebaseEnvironment.js';

export const API_BASE_URL_VARIABLE = 'VITE_ROUTE2UNIKL_API_BASE_URL';
export const DEFAULT_EMULATOR_API_BASE_URL = 'http://localhost:8000';

const LOOPBACK_HOSTS = new Set(['localhost', '127.0.0.1', '[::1]']);
const HOSTNAME = /^(?=.{1,253}$)[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$/;

const fail = (message) => {
  throw new FirebaseEnvironmentError(message);
};

const parse = (value) => {
  if (typeof value !== 'string' || value === '' || value !== value.trim() || value.includes('*')) return null;
  try {
    return new URL(value);
  } catch {
    return null;
  }
};

/** The validated backend origin for `env` (the same variables firebase.js passes), or FirebaseEnvironmentError. */
export const resolveApiBaseUrl = (env) => {
  const environment = env?.[ENVIRONMENT_VARIABLE];
  if (!ENVIRONMENTS.includes(environment)) {
    fail(`${ENVIRONMENT_VARIABLE} must be set explicitly to 'emulator', 'staging' or 'production'.`);
  }
  const value = env[API_BASE_URL_VARIABLE];
  const cloud = environment !== EMULATOR_ENVIRONMENT;
  if (value === undefined || value === '') {
    if (cloud) fail(`${API_BASE_URL_VARIABLE} must be set in ${environment} mode (the https address of the backend).`);
    return DEFAULT_EMULATOR_API_BASE_URL;
  }
  const url = parse(value);
  const exactOrigin = url && url.origin === value && url.username === '' && url.password === ''
    && url.pathname === '/' && url.search === '' && url.hash === '';
  if (!exactOrigin) {
    fail(`${API_BASE_URL_VARIABLE} must be an exact origin such as https://api.<your-domain> (no path, query or trailing slash).`);
  }
  const loopback = LOOPBACK_HOSTS.has(url.hostname);
  if (isLocalStaging(env)) {
    if (!loopback || url.port === '' || !['http:', 'https:'].includes(url.protocol)) {
      fail(`${API_BASE_URL_VARIABLE} must be a loopback address with a port in local staging, for example http://127.0.0.1:8001.`);
    }
  } else if (isLocalProduction(env)) {
    if (!loopback || url.port === '' || !['http:', 'https:'].includes(url.protocol)) {
      fail(`${API_BASE_URL_VARIABLE} must be a loopback address with a port in local production, for example http://127.0.0.1:8002.`);
    }
  } else if (cloud) {
    if (url.protocol !== 'https:') fail(`${API_BASE_URL_VARIABLE} must use https in ${environment} mode.`);
    if (loopback || !HOSTNAME.test(url.hostname)) fail(`${API_BASE_URL_VARIABLE} must name a public host in ${environment} mode.`);
  } else if (!loopback || url.port === '' || !['http:', 'https:'].includes(url.protocol)) {
    fail(`${API_BASE_URL_VARIABLE} must be a loopback address with a port in emulator mode, for example http://127.0.0.1:8000.`);
  }
  return url.origin;
};
