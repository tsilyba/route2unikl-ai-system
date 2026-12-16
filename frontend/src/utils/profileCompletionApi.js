// frontend/src/utils/profileCompletionApi.js
//
// Profile completion (M6-2) for an existing, active student account WITHOUT a users/{uid} profile (production has
// accounts created before their profile, M6-1). The backend (POST /api/account/complete-profile) creates the profile
// with the caller's verified uid and the email Firebase Authentication stores; the page sends only the name and the
// student type. Administrators are never asked to create a student profile. Available where the backend account
// workflow is offered (the `backendRegistration` capability); elsewhere the student is told to contact the
// administrator. `request` is authFetch (apiClient.js) in the app and a mock in tests.

import { protectedRequestHeaders } from './appCheck.js';

export const PROFILE_STATUS_PATH = '/api/account/profile-status';
export const COMPLETE_PROFILE_PATH = '/api/account/complete-profile';
export const STUDENT_TYPES = Object.freeze([
  { value: 'spm_leaver', label: 'SPM Leaver' },
  { value: 'form_4_5', label: 'Form 4 / Form 5 Student' },
]);

export const PROFILE_MESSAGES = Object.freeze({
  success: 'Your profile is complete.',
  exists: 'Your profile already exists.',
  invalid: 'Please enter your full name (up to 100 characters) and choose your student type.',
  rateLimited: 'Too many attempts. Please wait a while and try again.',
  unavailable: 'Your profile could not be saved right now. Please try again in a moment.',
  notAvailable: 'Profile completion is not available here. Please contact the Route2UniKL administrator.',
  network: "We couldn't reach the Route2UniKL server. Please check your connection and try again.",
  protectionUnavailable: 'Your profile could not be saved because the security check could not be completed. Please reload the page and try again.',
});

/** 'missing' | 'present' | 'not_required', or null when the status cannot be read (never guessed). */
export const fetchProfileStatus = async (request) => {
  try {
    const response = await request(PROFILE_STATUS_PATH, { method: 'GET' });
    if (!response.ok) return null;
    const body = await response.json();
    return ['missing', 'present', 'not_required'].includes(body?.profile) ? body.profile : null;
  } catch {
    return null;
  }
};

/** Map the backend's answer to { ok, message } (codes only). */
export const profileCompletionResult = (status, body) => {
  if (status === 201) return { ok: true, message: PROFILE_MESSAGES.success };
  if (status === 409) return { ok: true, message: PROFILE_MESSAGES.exists };
  if (status === 422) return { ok: false, message: PROFILE_MESSAGES.invalid };
  if (status === 429) return { ok: false, message: PROFILE_MESSAGES.rateLimited };
  if (status === 404) return { ok: false, message: PROFILE_MESSAGES.notAvailable };
  return { ok: false, message: body?.code === 'PROFILE_NOT_REQUIRED' ? PROFILE_MESSAGES.notAvailable : PROFILE_MESSAGES.unavailable };
};

export const validateProfileInput = ({ name, role } = {}) => {
  const clean = typeof name === 'string' ? name.trim() : '';
  if (!clean || Array.from(clean).length > 100 || /\p{Cc}/u.test(clean)) return null;
  if (!STUDENT_TYPES.some((type) => type.value === role)) return null;
  return { name: clean, role };
};

// `appCheck` ({ required, getToken }, firebase.js): the backend protects profile completion like registration (M6-3D);
// where a token is required and none can be obtained, nothing is sent.
export const completeProfile = async (request, input, appCheck = null) => {
  const valid = validateProfileInput(input);
  if (!valid) return { ok: false, message: PROFILE_MESSAGES.invalid };
  const protectionHeaders = await protectedRequestHeaders(appCheck);
  if (protectionHeaders === null) return { ok: false, message: PROFILE_MESSAGES.protectionUnavailable };
  let response;
  try {
    response = await request(COMPLETE_PROFILE_PATH, {
      method: 'POST', body: JSON.stringify(valid), headers: protectionHeaders,
    });
  } catch {
    return { ok: false, message: PROFILE_MESSAGES.network };
  }
  const body = await response.json().catch(() => null);
  return profileCompletionResult(response.status, body);
};
