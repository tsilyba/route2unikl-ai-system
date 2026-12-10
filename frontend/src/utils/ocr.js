// frontend/src/utils/ocr.js
//
// Helpers for result-slip reading (Student Batch 1B). Plain JavaScript, testable with:
//   node --test src/utils/ocr.test.js
//
// The browser never calls an OCR provider and never holds a provider key: the image goes to the Route2UniKL backend
// (POST /api/me/ocr/result-slip), which checks provider policy, consent, limits and the image itself. These checks
// are a usability aid only; the server repeats all of them.

export const MANUAL_FALLBACK = 'You can enter your results manually instead.';

export class OcrRequestError extends Error {
  constructor(status, code = null, message = null) {
    super(message || `Result-slip request failed (HTTP ${status})`);
    this.name = 'OcrRequestError';
    this.status = status;
    this.code = code;
    this.serverMessage = message;
  }
}

// The consent decision for exactly the notice that was shown (the server refuses any other version or provider).
export const consentPayload = (notice, accepted) => ({
  version: notice.version,
  purpose: notice.purpose,
  provider: notice.provider,
  accepted: accepted === true,
});

const formatMb = (bytes) => `${Math.round((bytes / (1024 * 1024)) * 10) / 10} MB`;

// A short reason the chosen file cannot be sent, or null.
export const checkImageFile = (file, limits) => {
  if (!file) return 'Choose a photo or scan of your result slip.';
  const types = limits?.types ?? ['image/jpeg', 'image/png', 'image/webp'];
  if (!types.includes(file.type)) return 'Please choose a JPEG, PNG or WebP image.';
  const max = limits?.max_bytes ?? 5 * 1024 * 1024;
  if (file.size > max) return `The image is too large (maximum ${formatMb(max)}). Crop it or use a smaller photo.`;
  if (file.size < 1024) return 'The file is too small to be a readable photo.';
  return null;
};

// What the student sees for a failed request. Always offers manual entry.
export const describeOcrError = (error) => {
  if (error?.name === 'ApiAuthError') return error.message;
  if (error instanceof TypeError) return `Can't reach the Route2UniKL server. ${MANUAL_FALLBACK}`;
  if (error?.serverMessage) return error.serverMessage;
  return `The result slip could not be read right now. ${MANUAL_FALLBACK}`;
};

// Which part of the reading panel to show.
export const readerState = (status) => {
  if (!status) return 'loading';
  if (!status.consent?.valid) return status.consent?.outdated ? 'consent-outdated' : 'needs-consent';
  return status.enabled ? 'ready-to-upload' : 'consented-but-unavailable';
};
