// frontend/src/utils/academicProfileApi.js
//
// Calls to the student academic-profile endpoints (Student Batch 1), through authFetch, which attaches the Firebase ID
// token. The backend takes the student's identity from that token only; no call sends a user ID.
import { authFetch } from './apiClient';
import { AcademicProfileRequestError } from './academicProfile';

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
    if (Array.isArray(detail)) {
      throw new AcademicProfileRequestError(response.status, 'VALIDATION_FAILED',
        detail.map((d) => `${(d.loc ?? []).filter((p) => p !== 'body').join('.')}: ${d.msg}`));
    }
    throw new AcademicProfileRequestError(response.status, detail?.code ?? null, detail?.reasons ?? []);
  }
  return body;
};

const send = (method, path, body) => request(path, { method, body: body === undefined ? undefined : JSON.stringify(body) });

export const fetchAcademicReference = () => request('/api/me/academic-reference');
export const fetchAcademicProfile = () => request('/api/me/academic-profile');
export const saveAcademicProfile = (payload) => send('PUT', '/api/me/academic-profile', payload);
export const confirmOcrDraft = (payload) => send('POST', '/api/me/academic-profile/ocr-draft/confirm', payload);
export const discardOcrDraft = () => send('POST', '/api/me/academic-profile/ocr-draft/discard');
// Local emulators only (capability ocrSimulation): a fixed synthetic reading, no image and no provider.
export const simulateOcrDraft = () => send('POST', '/api/me/academic-profile/ocr-draft/simulate');
