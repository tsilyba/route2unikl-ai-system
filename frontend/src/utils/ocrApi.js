// frontend/src/utils/ocrApi.js
//
// Calls to the result-slip reading endpoints (Student Batch 1B), through authFetch, which attaches the Firebase ID
// token. No call sends a user ID, and no call reaches an OCR provider directly.
import { authFetch } from './apiClient';
import { OcrRequestError } from './ocr';

const readJson = async (response) => {
  try {
    return await response.json();
  } catch {
    return null;
  }
};

const request = async (path, options) => {
  const response = await authFetch(path, options);
  const body = await readJson(response);
  if (!response.ok) {
    const detail = body?.detail;
    throw new OcrRequestError(response.status, detail?.code ?? null, typeof detail?.message === 'string' ? detail.message : null);
  }
  return body;
};

export const fetchOcrStatus = () => request('/api/me/ocr/status');

export const recordOcrConsent = (payload) => request('/api/me/ocr/consent', { method: 'POST', body: JSON.stringify(payload) });

// The image is sent as the raw request body with its own type; the server keeps it in memory only.
export const uploadResultSlip = (file) => request('/api/me/ocr/result-slip', {
  method: 'POST',
  headers: { 'Content-Type': file.type },
  body: file,
});
