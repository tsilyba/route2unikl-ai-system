// frontend/src/utils/recommendationApi.js
//
// The authenticated structured recommendation and preparation-plan endpoints (Student Batch 3), through authFetch,
// which attaches the Firebase ID token. No call sends a user ID, grades, interests or scores: the server reads the
// caller's own stored evidence. A failure is reported; nothing falls back to bundled JSON or a legacy endpoint.
import { authFetch } from './apiClient';
import { StudentApiError } from './recommendations';

const request = async (path) => {
  const response = await authFetch(path);
  let body;
  try {
    body = await response.json();
  } catch {
    body = null;
  }
  if (!response.ok) {
    const detail = body?.detail;
    throw new StudentApiError(response.status, detail?.code ?? null,
      typeof detail?.message === 'string' ? detail.message : null, detail ?? null);
  }
  return body;
};

export const fetchRecommendations = () => request('/api/me/recommendations');

export const fetchPreparationPlan = (programId) =>
  request(`/api/me/preparation-plan?programId=${encodeURIComponent(programId)}`);
