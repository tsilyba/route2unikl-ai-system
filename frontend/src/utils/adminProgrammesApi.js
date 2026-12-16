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

// ------------------------------------------------------------------------------- Admin Batch 2
const DRAFTS_PATH = '/api/admin/programme-drafts';
const draftPath = (draftId, suffix = '') => `${DRAFTS_PATH}/${encodeURIComponent(draftId)}${suffix}`;

// Drafts: reads in every mode; writes (including the M5-2 controlled publication) only where the backend enables
// admin catalogue writes (local emulators; an approved staging setup).
export const fetchProgrammeDrafts = (includeWithdrawn = false) =>
  requestJson(`${DRAFTS_PATH}${includeWithdrawn ? '?include_withdrawn=true' : ''}`);
export const fetchDraftTemplate = () => requestJson(`${DRAFTS_PATH}/template`);
export const fetchProgrammeDraft = (draftId) => requestJson(draftPath(draftId));
export const createProgrammeDraft = (programId, record, eligibility, reason) =>
  send('POST', DRAFTS_PATH, { program_id: programId, record, ...(eligibility ? { eligibility } : {}), reason });
export const updateProgrammeDraft = (draftId, version, reason, record, eligibility) =>
  send('PUT', draftPath(draftId), { expected_version: version, reason, record, ...(eligibility ? { eligibility } : {}) });
export const withdrawProgrammeDraft = (draftId, version, reason) =>
  send('POST', draftPath(draftId, '/withdraw'), { expected_version: version, reason });
// M5-2: controlled publication; the server re-checks everything and needs the typed programme ID and code.
export const publishProgrammeDraft = (draftId, version, reason, confirmProgramId, confirmProgrammeCode) =>
  send('POST', draftPath(draftId, '/publish'), {
    expected_version: version, reason, confirm_program_id: confirmProgramId, confirm_programme_code: confirmProgrammeCode,
  });

// Read-only overviews (dashboard, M5 criteria, M6 resources, combined audit).
export const fetchAdminDashboard = () => requestJson('/api/admin/dashboard');
export const fetchCriteriaOverview = () => requestJson('/api/admin/criteria');
export const fetchResourcesOverview = () => requestJson('/api/admin/resources');
export const fetchCombinedAudit = (query = '') => requestJson(`/api/admin/audit${query}`);

// M7: system information and announcements (writes: local emulators only).
const ANNOUNCEMENTS_PATH = '/api/admin/system/announcements';
export const fetchSystemInfo = () => requestJson('/api/admin/system/info');
export const fetchAnnouncements = () => requestJson(ANNOUNCEMENTS_PATH);
export const createAnnouncement = (title, body) => send('POST', ANNOUNCEMENTS_PATH, { title, body });
export const updateAnnouncement = (id, version, title, body) =>
  send('PUT', `${ANNOUNCEMENTS_PATH}/${encodeURIComponent(id)}`, { expected_version: version, title, body });
export const changeAnnouncementStatus = (id, version, action) =>
  send('POST', `${ANNOUNCEMENTS_PATH}/${encodeURIComponent(id)}/${encodeURIComponent(action)}`, { expected_version: version });
export const checkDraftEligibility = (draftId, eligibility) =>
  send('POST', `${DRAFTS_PATH}/eligibility-check`, { ...(draftId ? { draft_id: draftId } : {}), eligibility });

// Reference data for the draft forms: the record template, controlled values, active programmes and subjects.
// `takenIds`: every programme ID (archived and invalid included) and draft ID, for an early availability hint only.
export const loadDraftReference = async () => {
  const [template, all, reference, drafts] = await Promise.all([
    fetchDraftTemplate(), fetchAdminProgrammes(), fetchProgrammeReferenceData(), fetchProgrammeDrafts(true)]);
  const takenIds = new Set([...all.items.map((p) => p.program_id), ...all.invalid_ids, ...drafts.items.map((d) => d.draft_id)]);
  return { template, programmes: all.items.filter((p) => p.status === 'active'), subjects: reference.subjects, takenIds };
};
