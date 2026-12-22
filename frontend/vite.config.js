import process from 'node:process'
import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import {
  BROWSER_ENV_PREFIX,
  SOURCE_ENV_PREFIX,
  browserEnvironmentDefines,
  selectBrowserEnvironment,
} from './src/utils/browserEnvironment.js'
import { BUILD_MANIFEST_FILE, buildManifest } from './src/utils/buildManifest.js'

// M6-3D: every staging/production build carries route2unikl-build.json (environment + public project ID only), which the
// Firebase Hosting predeploy hook checks against the deploy target (src/utils/buildManifest.js). Not uploaded.
const buildManifestPlugin = (selection) => ({
  name: 'route2unikl-build-manifest',
  apply: 'build',
  generateBundle() {
    const manifest = buildManifest(selection)
    if (manifest) {
      this.emitFile({ type: 'asset', fileName: BUILD_MANIFEST_FILE, source: `${JSON.stringify(manifest, null, 2)}
` })
    }
  },
})

// M6-2 completion (strict environment isolation; src/utils/browserEnvironment.js). Vite exposes NO variable to the
// browser by itself (envPrefix matches nothing). The complete environment (the .env files for this mode, with the
// variables set in the terminal taking precedence, as in Vite) is validated here, in Node, and only the selected
// environment's variables are defined for the browser. frontend/.env (production web configuration) therefore never
// reaches a staging bundle or the emulator dev server.
//
// M5-2 (finding L-B), kept: a build is validated BEFORE anything is bundled. A missing, invalid, mixed or emulator
// configuration fails the build with the reason (variable names only). Emulator mode exists only in the dev server.
// The dev server never stops on a refused configuration: the browser shows the "Route2UniKL cannot start" page.
// The same validators run again in the browser (firebase.js), so a bundle never trusts this check alone.
export default defineConfig(({ command, mode }) => {
  const build = command === 'build'
  const selection = selectBrowserEnvironment(loadEnv(mode, process.cwd(), SOURCE_ENV_PREFIX), { dev: !build })
  if (selection.error) {
    if (build) throw new Error(`Route2UniKL build refused: ${selection.error}`)
    console.warn(`Route2UniKL configuration refused (the browser will show the error page): ${selection.error}`)
  } else {
    console.info(`Route2UniKL ${build ? 'build' : 'dev server'}: ${selection.environment} configuration validated; `
      + `browser receives ${Object.keys(selection.variables).sort().join(', ')}.`)
  }
  // M6-3F: a local-staging dev server (port 5174) keeps its own dependency cache, so it never re-optimises the cache
  // of the day-to-day emulator dev server (port 5173) running from the same folder.
  const localStaging = selection.variables.VITE_ROUTE2UNIKL_LOCAL_STAGING === 'true'
  // M6-4 P0A: a local-production dev server keeps its own dependency cache too.
  const localProduction = selection.variables.VITE_ROUTE2UNIKL_LOCAL_PRODUCTION === 'true'
  return {
    cacheDir: localStaging ? 'node_modules/.vite-local-staging'
      : localProduction ? 'node_modules/.vite-local-production' : 'node_modules/.vite',
    envPrefix: BROWSER_ENV_PREFIX,
    define: browserEnvironmentDefines(selection),
    plugins: [
      react(),
      tailwindcss(),
      buildManifestPlugin(selection),
    ],
  }
})
