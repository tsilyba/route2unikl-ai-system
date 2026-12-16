// frontend/scripts/verify-hosting-deploy.mjs — Firebase Hosting PREDEPLOY hook (firebase.json; M6-3D).
//
// Stops `firebase deploy --only hosting` (non-zero exit) unless the build in frontend/dist-hosting was made for the
// project being deployed to (GCLOUD_PROJECT, set by the Firebase CLI from --project) and the deploy is allowed by
// src/utils/buildManifest.js (staging builds to staging only; production locked). Prints names and reasons only.
import { readFileSync } from 'node:fs';
import process from 'node:process';
import { BUILD_MANIFEST_FILE, hostingDeployProblems } from '../src/utils/buildManifest.js';

const publicDir = new URL('../dist-hosting/', import.meta.url);
let manifest = null;
try {
  manifest = JSON.parse(readFileSync(new URL(BUILD_MANIFEST_FILE, publicDir), 'utf8'));
} catch {
  manifest = null;
}
const target = process.env.GCLOUD_PROJECT;
const problems = hostingDeployProblems(manifest, target);
if (problems.length > 0) {
  console.error(`Route2UniKL Hosting deploy REFUSED: ${problems.join('; ')}.`);
  process.exit(1);
}
console.info(`Route2UniKL Hosting deploy check passed: ${manifest.environment} build for ${target}.`);
