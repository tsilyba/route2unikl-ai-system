// frontend/src/firebase.js
import { deleteApp, initializeApp } from "firebase/app";
import { connectAuthEmulator, getAuth } from "firebase/auth";
import { connectFirestoreEmulator, getFirestore } from "firebase/firestore";
import {
  CONFIGURATION_FAILURE, FirebaseEnvironmentError, firebaseModuleExports, initializeFirebaseClients,
} from "./utils/firebaseEnvironment";
import { resolveApiBaseUrl } from "./utils/apiBaseUrl";
import { capabilitiesFor } from "./utils/environmentCapabilities";

// The Firebase environment is explicit (M3D-0B.1): VITE_ROUTE2UNIKL_ENV must be 'emulator',
// 'staging' or 'production', and is validated before Firebase is initialised (see
// utils/firebaseEnvironment.js). An invalid configuration initialises nothing, and an SDK failure
// afterwards counts as not initialised: auth and db are null, firebaseConfigError explains why
// (in fixed words, never the SDK's), and main.jsx shows that message instead of the app.
// M6-2 completion (strict environment isolation; utils/browserEnvironment.js): this module never reads a VITE_*
// variable from import.meta.env (Vite exposes none). vite.config.js validated the COMPLETE environment in Node and
// defined __ROUTE2UNIKL_BROWSER_ENV__ with only the selected environment's variables (a staging bundle holds no
// production value and vice versa), or __ROUTE2UNIKL_BROWSER_ENV_ERROR__ with the reason it was refused (dev server).
// Both are validated again here; nothing falls back to another environment.
// M5-2: the backend address (VITE_ROUTE2UNIKL_API_BASE_URL; utils/apiBaseUrl.js) is validated FIRST. An invalid or
// missing value in staging/production is a configuration failure: Firebase is not initialised and the error page
// is shown (no default, no fallback to another environment). Emulator mode defaults to http://localhost:8000.
/* global __ROUTE2UNIKL_BROWSER_ENV__, __ROUTE2UNIKL_BROWSER_ENV_ERROR__ */
const browserEnv = Object.freeze({ ...__ROUTE2UNIKL_BROWSER_ENV__, DEV: import.meta.env.DEV });

let apiBaseUrl = null;
let apiConfigurationError = null;
try {
  if (__ROUTE2UNIKL_BROWSER_ENV_ERROR__) {
    throw new FirebaseEnvironmentError(__ROUTE2UNIKL_BROWSER_ENV_ERROR__);
  }
  apiBaseUrl = resolveApiBaseUrl(browserEnv);
} catch (error) {
  apiConfigurationError = error;
}

const firebase = apiConfigurationError
  ? Object.freeze({ ok: false, reason: CONFIGURATION_FAILURE, error: apiConfigurationError })
  : initializeFirebaseClients(
  browserEnv,
  { initializeApp, deleteApp, getAuth, getFirestore, connectAuthEmulator, connectFirestoreEmulator },
);

// The emulator connection was decided above (useEmulators stays internal to firebaseEnvironment.js).
// Account-management behaviour comes from explicit capabilities of the validated environment
// (M3D-0B.2 Step 2a; utils/environmentCapabilities.js): null when Firebase is not available, so none.
const { auth, db, firebaseEnvironment, firebaseConfigError, firebaseErrorKind } = firebaseModuleExports(firebase);
const capabilities = capabilitiesFor(firebaseEnvironment);

if (firebaseConfigError) {
  console.error(`Firebase was not initialised: ${firebaseConfigError}`);
}

//export
export { auth, db, capabilities, firebaseEnvironment, firebaseConfigError, firebaseErrorKind };
// The validated backend origin, or null when the configuration was refused (the app is then not rendered).
const exportedApiBaseUrl = firebaseConfigError ? null : apiBaseUrl;
export { exportedApiBaseUrl as apiBaseUrl };
