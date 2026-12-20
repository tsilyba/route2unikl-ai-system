// frontend/src/utils/profileEdit.js
//
// Student Profile page save (M6-4 DATA-01). The Profile editor owns exactly one users/{uid} field: `name` (the email
// is shown read-only, the student type is display only; docs/PROJECT_STATUS.md "Profile read and name edit"). Every
// other field belongs to another workflow (registration: email, role, createdAt; journey pages: currentStep, progress
// flags, chosenInterests, updatedAt via utils/journeyProgress.js) and is never sent from this page.
//
// Before DATA-01 the page saved the WHOLE document it read when it opened; a field changed elsewhere afterwards (for
// example currentStep in another tab) was silently written back with its stale value. Now the save sends only the
// owned fields the student actually changed, compared with the values the page loaded: an unchanged profile writes
// nothing, so it can never replace newer data.
//
// Same-field edits from two tabs: the last saved name wins (the student's own single field; no conflict workflow is
// defined). The document is never created here (registration does): updateDoc on a missing profile fails, as before.
//
// No Firebase import: the caller passes { db, doc, updateDoc } from 'firebase/firestore', so the same code runs in the
// app, in the Node unit tests and against the Firestore emulator (firestore-tests).

export const PROFILE_EDITABLE_FIELDS = Object.freeze(['name']);

// The owned fields whose edited value differs from the loaded value. Pure function.
export const profileEditUpdate = (loaded, edited) => {
  const before = loaded && typeof loaded === 'object' ? loaded : {};
  const after = edited && typeof edited === 'object' ? edited : {};
  const update = {};
  for (const field of PROFILE_EDITABLE_FIELDS) {
    if (Object.hasOwn(after, field) && after[field] !== before[field]) update[field] = after[field];
  }
  return update;
};

// Saves the student's own changed Profile fields. Resolves to the fields written ({} when nothing changed: no write).
export const saveProfileEdits = async ({ db, doc, updateDoc }, uid, loaded, edited) => {
  const update = profileEditUpdate(loaded, edited);
  if (Object.keys(update).length === 0) return update;
  await updateDoc(doc(db, 'users', uid), update);
  return update;
};
