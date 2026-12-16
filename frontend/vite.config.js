import process from 'node:process'
import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { resolveFirebaseEnvironment } from './src/utils/firebaseEnvironment.js'
import { resolveApiBaseUrl } from './src/utils/apiBaseUrl.js'

// M5-2 (finding L-B): a production build is validated BEFORE anything is bundled. A missing, invalid or emulator
// configuration fails the build with the reason (variable names only), instead of producing a bundle that can only
// show the "Route2UniKL cannot start" page. Emulator mode exists only in the Vite dev server. The same validators run
// again in the browser (firebase.js), so a bundle never trusts this check alone.
const validateBuildEnvironment = (mode) => ({
  name: 'route2unikl-build-environment',
  apply: 'build',
  configResolved() {
    // loadEnv: the .env files for this mode, with the variables set in the terminal taking precedence (as in Vite).
    const env = { ...loadEnv(mode, process.cwd(), 'VITE_'), DEV: false }
    try {
      const resolved = resolveFirebaseEnvironment(env)
      resolveApiBaseUrl(env)
      console.info(`Route2UniKL build: ${resolved.environment} configuration validated.`)
    } catch (error) {
      throw new Error(`Route2UniKL build refused: ${error.message}`, { cause: error })
    }
  },
})

export default defineConfig(({ mode }) => ({
  plugins: [
    react(),
    tailwindcss(),
    validateBuildEnvironment(mode),
  ],
}))
