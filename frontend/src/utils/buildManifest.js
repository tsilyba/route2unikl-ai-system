// frontend/src/utils/buildManifest.js
//
// Build manifest and Firebase Hosting deploy guard (M6-3D).
//
// vite.config.js writes BUILD_MANIFEST_FILE into the build output: the validated environment and its PUBLIC Firebase
// project ID (nothing else; no key, URL or value). firebase.json excludes it from the upload. The Hosting predeploy hook
// (frontend/scripts/verify-hosting-deploy.mjs) compares it with the project the Firebase CLI is deploying to
// (GCLOUD_PROJECT) and stops the deploy on any mismatch, so a staging bundle can never be deployed to production or a
// production bundle to staging, and a missing or foreign manifest never deploys.
//
// Production Hosting deploys are LOCKED here until a separately approved production release changes
// PRODUCTION_HOSTING_DEPLOY_AUTHORISED in a reviewed commit (as the catalogue release lock).
//
// Pure module (no Vite, browser, Firebase or file access): vite.config.js, the hook and the tests import it.

export const BUILD_MANIFEST_FILE = 'route2unikl-build.json';
export const BUILD_MANIFEST_FORMAT = 'route2unikl-build/1';
export const HOSTING_PRODUCTION_PROJECT = 'route2unikl';
export const PRODUCTION_HOSTING_DEPLOY_AUTHORISED = false;

const PROJECT_VARIABLE = Object.freeze({
  staging: 'VITE_STAGING_FIREBASE_PROJECT_ID',
  production: 'VITE_FIREBASE_PROJECT_ID',
});

/** The manifest for a validated build selection (browserEnvironment.js), or null (emulator / refused: no build). */
export const buildManifest = (selection) => {
  const name = PROJECT_VARIABLE[selection?.environment];
  const projectId = name ? selection.variables?.[name] : undefined;
  if (typeof projectId !== 'string' || projectId === '') return null;
  return Object.freeze({ format: BUILD_MANIFEST_FORMAT, environment: selection.environment, firebaseProjectId: projectId });
};

/** Problems that must stop a Hosting deploy of `manifest` to `targetProject` (empty list = allowed). */
export const hostingDeployProblems = (manifest, targetProject) => {
  const problems = [];
  if (typeof targetProject !== 'string' || targetProject === '') {
    return ['the target project is unknown (GCLOUD_PROJECT is not set): deploy with an explicit --project'];
  }
  if (!manifest || manifest.format !== BUILD_MANIFEST_FORMAT) {
    return [`the build has no valid ${BUILD_MANIFEST_FILE}: build it with this repository's vite.config.js`];
  }
  if (manifest.firebaseProjectId !== targetProject) {
    problems.push(`the build targets project '${manifest.firebaseProjectId}', not the deploy target '${targetProject}'`);
  }
  if (targetProject === HOSTING_PRODUCTION_PROJECT) {
    if (manifest.environment !== 'production') problems.push('only a production build may be deployed to production');
    if (!PRODUCTION_HOSTING_DEPLOY_AUTHORISED) {
      problems.push('production Hosting deploys are locked (PRODUCTION_HOSTING_DEPLOY_AUTHORISED is false)');
    }
  } else if (manifest.environment !== 'staging') {
    problems.push('only a staging build may be deployed to a non-production project');
  }
  return problems;
};
