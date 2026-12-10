// frontend/src/utils/assessmentApi.js
//
// Calls to the server-owned AI assessment (Student Batch 2), through authFetch, which attaches the Firebase ID token.
// No call sends a user ID, interests, an answer key or a score.
import { authFetch } from './apiClient';
import { AssessmentRequestError } from './assessment';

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
    throw new AssessmentRequestError(response.status, detail?.code ?? null,
      typeof detail?.message === 'string' ? detail.message : null, detail ?? null);
  }
  return body;
};

export const fetchCurrentAssessment = () => request('/api/assessment/current');

export const startAssessment = () => request('/api/assessment/start', { method: 'POST', body: JSON.stringify({}) });

export const submitAssessment = (payload) => request('/api/assessment/submit', { method: 'POST', body: JSON.stringify(payload) });

// Autosave of the selections so far (option indices or null) with the progress revision this tab last saw.
export const saveAssessmentProgress = (payload) => request('/api/assessment/progress', { method: 'PUT', body: JSON.stringify(payload) });
