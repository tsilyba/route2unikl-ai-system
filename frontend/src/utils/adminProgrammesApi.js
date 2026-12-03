// frontend/src/utils/adminProgrammesApi.js
//
// Calls to the Admin "Manage Programmes" endpoints (Admin Batch 1), through authFetch, which attaches the Firebase
// ID token. The backend checks the admin claim on every request (require_admin). The write endpoints exist only
// when the backend runs with the local Firebase emulators; the browser never writes Firestore itself.
import { authFetch } from './apiClient';
import { AdminProgrammesRequestError, PROGRAMMES_API_PATH, readErrorBody } from './adminProgrammes';

const readJson = async (response) => {
  try {
    return await response.json();
  } catch {
    return null;
  }
};

const requestJson = async (path, options) => {
  const response = await authFetch(path, options);
  const body = await readJson(response);
  if (!response.ok) throw readErrorBody(response.status, body);
  if (!body || typeof body !== 'object') throw new AdminProgrammesRequestError(response.status, 'INVALID_RESPONSE');
  return body;
};

const programmePath = (programId, suffix = '') => `${PROGRAMMES_API_PATH}/${encodeURIComponent(programId)}${suffix}`;
const send = (method, path, body) => requestJson(path, { method, body: JSON.stringify(body) });

// Reads (every backend mode)
export const fetchAdminProgrammes = (query = '') => requestJson(`${PROGRAMMES_API_PATH}${query}`);
export const fetchProgrammeReferenceData = () => requestJson(`${PROGRAMMES_API_PATH}/reference-data`);
export const fetchAdminProgramme = (programId) => requestJson(programmePath(programId));
export const fetchProgrammeAudit = (programId) => requestJson(programmePath(programId, '/audit'));

// Writes (local emulator mode only). Each carries the version token read with the programme and a reason.
export const updateProgrammeDetails = (programId, version, reason, fields) =>
  send('PATCH', programmePath(programId, '/details'), { expected_version: version, reason, ...fields });

export const updateProgrammeResources = (programId, version, reason, resources) =>
  send('PUT', programmePath(programId, '/resources'), { expected_version: version, reason, resources });

export const updateProgrammeIntakes = (programId, version, reason, { intakes, sourceDocument, sourceAsAt }) =>
  send('PUT', programmePath(programId, '/intakes'), {
    expected_version: version, reason, application_intakes: intakes, source_document: sourceDocument,
    source_as_at: sourceAsAt,
  });

export const checkProgrammeEligibility = (programId, eligibility, acknowledgePositiveClaim) =>
  send('POST', programmePath(programId, '/eligibility/check'), {
    eligibility, acknowledge_positive_claim: acknowledgePositiveClaim,
  });

export const updateProgrammeEligibility = (programId, version, reason, eligibility, acknowledgePositiveClaim) =>
  send('PUT', programmePath(programId, '/eligibility'), {
    expected_version: version, reason, eligibility, acknowledge_positive_claim: acknowledgePositiveClaim,
  });

export const archiveProgramme = (programId, version, reason) =>
  send('POST', programmePath(programId, '/archive'), { expected_version: version, reason });

export const reactivateProgramme = (programId, version, reason) =>
  send('POST', programmePath(programId, '/reactivate'), { expected_version: version, reason });
