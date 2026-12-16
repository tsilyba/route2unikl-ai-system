// frontend/src/firebase.js
import { deleteApp, initializeApp } from "firebase/app";
import { connectAuthEmulator, getAuth } from "firebase/auth";
import { connectFirestoreEmulator, getFirestore } from "firebase/firestore";
import { CONFIGURATION_FAILURE, firebaseModuleExports, initializeFirebaseClients } from "./utils/firebaseEnvironment";
import { resolveApiBaseUrl } from "./utils/apiBaseUrl";
import { capabilitiesFor } from "./utils/environmentCapabilities";

// The Firebase environment is explicit (M3D-0B.1): VITE_ROUTE2UNIKL_ENV must be 'emulator',
// 'staging' or 'production', and is validated before Firebase is initialised (see
// utils/firebaseEnvironment.js). An invalid configuration initialises nothing, and an SDK failure
// afterwards counts as not initialised: auth and db are null, firebaseConfigError explains why
// (in fixed words, never the SDK's), and main.jsx shows that message instead of the app.
// Each variable is read by name so a build inlines only these, never the whole import.meta.env.
// M5-2: the backend address (VITE_ROUTE2UNIKL_API_BASE_URL; utils/apiBaseUrl.js) is validated FIRST. An invalid or
// missing value in staging/production is a configuration failure: Firebase is not initialised and the error page
// is shown (no default, no fallback to another environment). Emulator mode defaults to http://localhost:8000.
let apiBaseUrl = null;
let apiConfigurationError = null;
try {
  apiBaseUrl = resolveApiBaseUrl({
    VITE_ROUTE2UNIKL_ENV: import.meta.env.VITE_ROUTE2UNIKL_ENV,
    VITE_ROUTE2UNIKL_API_BASE_URL: import.meta.env.VITE_ROUTE2UNIKL_API_BASE_URL,
  });
} catch (error) {
  apiConfigurationError = error;
}

const firebase = apiConfigurationError
  ? Object.freeze({ ok: false, reason: CONFIGURATION_FAILURE, error: apiConfigurationError })
  : initializeFirebaseClients(
  {
    DEV: import.meta.env.DEV,
    VITE_ROUTE2UNIKL_ENV: import.meta.env.VITE_ROUTE2UNIKL_ENV,
    VITE_USE_FIREBASE_EMULATORS: import.meta.env.VITE_USE_FIREBASE_EMULATORS,
    VITE_FIREBASE_API_KEY: import.meta.env.VITE_FIREBASE_API_KEY,
    VITE_FIREBASE_AUTH_DOMAIN: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN,
    VITE_FIREBASE_PROJECT_ID: import.meta.env.VITE_FIREBASE_PROJECT_ID,
    VITE_FIREBASE_STORAGE_BUCKET: import.meta.env.VITE_FIREBASE_STORAGE_BUCKET,
    VITE_FIREBASE_MESSAGING_SENDER_ID: import.meta.env.VITE_FIREBASE_MESSAGING_SENDER_ID,
    VITE_FIREBASE_APP_ID: import.meta.env.VITE_FIREBASE_APP_ID,
    VITE_ROUTE2UNIKL_STAGING_PROJECT_ID: import.meta.env.VITE_ROUTE2UNIKL_STAGING_PROJECT_ID,
    VITE_STAGING_FIREBASE_API_KEY: import.meta.env.VITE_STAGING_FIREBASE_API_KEY,
    VITE_STAGING_FIREBASE_AUTH_DOMAIN: import.meta.env.VITE_STAGING_FIREBASE_AUTH_DOMAIN,
    VITE_STAGING_FIREBASE_PROJECT_ID: import.meta.env.VITE_STAGING_FIREBASE_PROJECT_ID,
    VITE_STAGING_FIREBASE_STORAGE_BUCKET: import.meta.env.VITE_STAGING_FIREBASE_STORAGE_BUCKET,
    VITE_STAGING_FIREBASE_MESSAGING_SENDER_ID: import.meta.env.VITE_STAGING_FIREBASE_MESSAGING_SENDER_ID,
    VITE_STAGING_FIREBASE_APP_ID: import.meta.env.VITE_STAGING_FIREBASE_APP_ID,
  },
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
