// frontend/src/utils/firebaseEmulator.js
//
// Local Firebase emulator settings (M3B-1B-P1-B2B/C). Since M3D-0B.1 the browser uses them only
// with VITE_ROUTE2UNIKL_ENV=emulator in the Vite dev server (see firebaseEnvironment.js); a build
// never does. In emulator mode the app uses the demo project and no production configuration value,
// so no request can reach a real Firebase project. Hosts match firebase.json (loopback only).

export const EMULATOR_PROJECT_ID = 'demo-route2unikl';
export const AUTH_EMULATOR_URL = 'http://127.0.0.1:9099';
export const FIRESTORE_EMULATOR_HOST = '127.0.0.1';
export const FIRESTORE_EMULATOR_PORT = 8080;

// The emulators accept any API key; nothing here identifies the production project.
export const emulatorFirebaseConfig = () => ({
  apiKey: 'demo-api-key',
  authDomain: `${EMULATOR_PROJECT_ID}.firebaseapp.com`,
  projectId: EMULATOR_PROJECT_ID,
  appId: 'demo-app-id',
});
