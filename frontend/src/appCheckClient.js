// frontend/src/appCheckClient.js
//
// Firebase App Check for the protected backend requests (registration, profile completion; M6-3D). Kept out of
// firebase.js, whose SDK imports are fixed and validated: this module only reads what firebase.js exported (the
// validated environment and the initialised app) and the same validated browser constant.
// Required outside the emulator. App Check (reCAPTCHA Enterprise) is INITIALISED only when the first token is needed:
// importing the SDK functions loads no script and makes no request. No debug provider or token is ever used.
/* global __ROUTE2UNIKL_BROWSER_ENV__ */
import { auth, firebaseEnvironment } from './firebase';
import { ReCaptchaEnterpriseProvider, getToken, initializeAppCheck } from 'firebase/app-check';
import { appCheckSettings, createAppCheckTokenSource } from './utils/appCheck';

const settings = appCheckSettings({ ...__ROUTE2UNIKL_BROWSER_ENV__, DEV: import.meta.env.DEV }, firebaseEnvironment);

export const appCheck = Object.freeze({
  required: settings.required,
  getToken: createAppCheckTokenSource(settings, {
    currentApp: () => auth?.app ?? null,
    loadSdk: async () => ({ initializeAppCheck, ReCaptchaEnterpriseProvider, getToken }),
  }),
});
