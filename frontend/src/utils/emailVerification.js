// frontend/src/utils/emailVerification.js
//
// The email-verification state shown on the Profile page, taken ONLY from the signed-in Firebase Authentication user
// (User.emailVerified). Nothing is inferred: "verified" requires the strict boolean true, "unverified" the strict
// boolean false; a missing user (still loading, signed out) or any other value is "unknown", for which no badge is shown.
// Route2UniKL has no email-verification workflow; this only reports what Firebase Authentication says.

export const EMAIL_VERIFICATION = Object.freeze({
  verified: 'verified',
  unverified: 'unverified',
  unknown: 'unknown',
});

export const emailVerificationState = (user) => {
  if (!user || typeof user !== 'object') return EMAIL_VERIFICATION.unknown;
  if (user.emailVerified === true) return EMAIL_VERIFICATION.verified;
  if (user.emailVerified === false) return EMAIL_VERIFICATION.unverified;
  return EMAIL_VERIFICATION.unknown;
};

// The badge for each state; `null` means no badge.
export const emailVerificationBadge = (state) => {
  if (state === EMAIL_VERIFICATION.verified) return { label: 'Verified', tone: 'verified' };
  if (state === EMAIL_VERIFICATION.unverified) return { label: 'Not verified', tone: 'unverified' };
  return null;
};
