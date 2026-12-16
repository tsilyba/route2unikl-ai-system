// firestore-tests/rules.test.mjs
//
// Route2UniKL - Firestore Security Rules tests: the PRODUCTION rules file ../firestore.rules (the file firebase.json
// deploys), with the account-access guard adopted in M5-2 (findings F-1, F-3) and no browser ai_assessments writes
// (F-2). The tests live in account-access.suite.mjs (sections 0-18, including the shared regression sections 1-12).
// Runs ONLY against the local Firestore emulator under a demo- project ID (a "demo-" project can never reach
// production).
//
// Run from OUTSIDE the repository (the Firebase CLI deletes firebase-debug.log in its working directory; see
// CLAUDE.md): firebase emulators:exec --only firestore --project demo-route2unikl --config <repo>/firebase.json
//   "node --test --test-reporter=spec <repo>/firestore-tests/rules.test.mjs"
// (requires the Firebase CLI and Java).

import './account-access.suite.mjs';
