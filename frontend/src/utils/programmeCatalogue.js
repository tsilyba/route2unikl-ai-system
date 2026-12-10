// frontend/src/utils/programmeCatalogue.js
//
// The public programme catalogue as students see it (All Programmes, Dashboard). `programs` is public-read in
// firestore.rules, so the browser receives every document, including programmes an administrator ARCHIVED. Like the
// backend repository (services/program_repository.py: list_programs without include_archived), only documents whose
// status is exactly "active" are shown; archived and malformed documents are left out. M5-1 integration correction:
// an admin archive now hides a programme here as it already did in recommendations and preparation plans.
//   node --test src/utils/programmeCatalogue.test.js

export const PROGRAMME_STATUS_ACTIVE = 'active';

export const isActiveProgramme = (programme) => programme?.status === PROGRAMME_STATUS_ACTIVE;

// Firestore query snapshot documents -> the active programmes, each with its document ID as `id`.
export const activeProgrammes = (documents) => (documents ?? [])
  .map((document) => ({ id: document.id, ...document.data() }))
  .filter(isActiveProgramme);
