# UI/UX — Start Here

This guide gets the **whole** Route2UniKL system (website + backend, student and admin) running on your Windows laptop
in **two separate modes**. You choose the mode by which windows you start; both can be installed side by side.

| | **Mode A — Real Firebase staging** | **Mode B — Local Firebase emulator** |
|---|---|---|
| What it is | The shared fictional **staging** project on the internet (`route2unikl-staging`) | A private copy of Firebase that runs **only on your laptop** (`demo-route2unikl`) |
| Use it for | Student journeys and **looking at** the admin pages | **All admin changes**: create, edit, publish, archive, disable, enable, delete |
| Website | http://localhost:5174 | http://localhost:5173 |
| Backend | http://127.0.0.1:8001 | http://127.0.0.1:8000 |
| Accounts | `r2u-staging-...` (passwords from Iffah) | `uiux-emulator-...` (created on your laptop — section 8.4) |
| Admin changes | Switched **off** — view only | Switched **on** |
| Can you break anything? | Be careful: other people use staging | No: reset it any time (section 8.6) |

Your branch is `feature/uiux-improvements`; pull requests go into `feature/student-module`. Docker is never needed.

## 1. Which mode for which feature

| Feature | Mode A (staging) | Mode B (emulator) |
|---|---|---|
| Student: dashboard, programmes, announcements, profile | Yes | Yes |
| Student: interests, academic results, recommendations, preparation plan | Yes — only with your own `r2u-staging-uiux-1` | Yes |
| Admin: dashboard, user lists and details, programmes, criteria, resources, change history (viewing) | Yes — **view only** | Yes |
| Admin: Manage Users — disable, enable, **delete** an account | **No** | Yes |
| Admin: announcements — create, edit, publish, archive | **No** | Yes |
| Admin: programme drafts — create, edit, check, publish, withdraw | **No** | Yes |
| Admin: programmes — edit details, intakes, resources, eligibility rules, archive, reactivate | **No** | Yes |
| Admin: Programme Criteria and Preparatory Resources — editing | **No** | Yes |
| AI assessment | "Not configured" — use **Skip for now** | Same |

Staging **never** allows admin changes from this setup: saving is switched off there on purpose. Use Mode B for them.

## 2. Install once

Install these, then open VS Code → **Terminal → New Terminal** (PowerShell) and check each version:

| Software | Check | Needed for |
|---|---|---|
| [Git for Windows](https://git-scm.com/download/win) | `git --version` | both |
| [VS Code](https://code.visualstudio.com) | | both |
| [Node.js 22 LTS](https://nodejs.org) | `node --version` → v22.x | both |
| [Python 3.12](https://www.python.org/downloads/) — tick **"Add python.exe to PATH"** | `python --version` → 3.12.x | both |
| [Google Cloud CLI](https://cloud.google.com/sdk/docs/install) | `gcloud --version` | Mode A |
| **Java 21 or newer**, e.g. `winget install Microsoft.OpenJDK.21` | `java -version` → 21 or higher | Mode B |
| **Firebase CLI**: `npm install -g firebase-tools` (no Firebase login needed) | `firebase --version` | Mode B |

Close and reopen VS Code after installing anything. The first emulator start downloads the Firestore emulator once
(internet needed). If Windows Firewall asks about Java or Node, you can choose **Cancel**: everything runs on 127.0.0.1.

## 3. Download the project

```powershell
git clone --branch feature/uiux-improvements https://github.com/tsilyba/route2unikl-ai-system.git
cd route2unikl-ai-system
git status          # must say: On branch feature/uiux-improvements
```

## 4. Website and backend setup (once, used by both modes)

From the main `route2unikl-ai-system` folder:

```powershell
cd frontend
npm ci
cd ..\backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pip check        # must say: No broken requirements found.
cd ..
```

(If `python --version` is not 3.12 but you have the `py` launcher, use `py -3.12 -m venv .venv`.)
`frontend\node_modules` and `backend\.venv` are ignored by Git — never add them.

---

## MODE A — Real Firebase staging

### 5. Mode A setup (once)

**5.1 Website settings.** Iffah sends you a small text file privately (10 lines, public Firebase web settings for
**staging**). In VS Code: Explorer → `frontend` → **New File** → name it exactly **`.env.staging.local`** → paste → save.
Check (inside `frontend`): `git check-ignore -v .env.staging.local` must print `frontend/.gitignore:15:*.local   .env.staging.local`.
Never create a file named just `.env`, never commit this file, never paste it into GitHub or a group chat.

**5.2 Backend login without keys.** The staging backend uses the staging-only service account
**`staging-uiux-backend@route2unikl-staging.iam.gserviceaccount.com`**. You never download a key: your Google account
(**nuramrhrahman@gmail.com**) is allowed to "act as" it until 10 Jan 2027. Run (a browser opens: sign in as
**nuramrhrahman@gmail.com** and click **Allow**):

```powershell
$env:CLOUDSDK_CONFIG = "$HOME\route2unikl-staging-uiux-backend"
gcloud auth application-default login --impersonate-service-account=staging-uiux-backend@route2unikl-staging.iam.gserviceaccount.com
Remove-Item Env:CLOUDSDK_CONFIG
```

This creates `C:\Users\<you>\route2unikl-staging-uiux-backend\application_default_credentials.json` — **outside** the
project. Do not move it into the project, do not share it, and never create or download a service-account key. If gcloud
suggests setting a "quota project", skip it.

### 6. Mode A — start staging (every time): two NEW PowerShell windows

**Window A1 — backend** (from the `backend` folder):

```powershell
Remove-Item Env:GOOGLE_APPLICATION_CREDENTIALS, Env:FIRESTORE_EMULATOR_HOST, Env:FIREBASE_AUTH_EMULATOR_HOST -ErrorAction SilentlyContinue
$env:ROUTE2UNIKL_FIREBASE_MODE = 'staging'
$env:ROUTE2UNIKL_STAGING_PROJECT_ID = 'route2unikl-staging'
$env:ROUTE2UNIKL_LOCAL_STAGING = 'enabled'
$env:ROUTE2UNIKL_STAGING_RUNTIME_SERVICE_ACCOUNT = 'staging-uiux-backend@route2unikl-staging.iam.gserviceaccount.com'
$env:ROUTE2UNIKL_SERVICE_ACCOUNT_PATH = "$HOME\route2unikl-staging-uiux-backend\application_default_credentials.json"
$env:ROUTE2UNIKL_CORS_ORIGINS = 'http://localhost:5174,http://127.0.0.1:5174'
$env:ROUTE2UNIKL_STAGING_CAPABILITIES = 'structured_recommendations'
$env:ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS = 'enabled'
$env:PYTHON_DOTENV_DISABLED = '1'
.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8001
```

You should see `Route2UniKL backend mode: staging (LOCAL STAGING ...)`, `Enabled capabilities: structured_recommendations`
and `Firebase successfully connected!`. Check http://127.0.0.1:8001/api/health/ready shows `{"status":"ready"}`.

**Window A2 — website** (from the `frontend` folder):

```powershell
node .\node_modules\vite\bin\vite.js --mode staging --host=127.0.0.1 --port=5174 --strictPort
```

It must say **"staging configuration validated"**. Open **http://localhost:5174**. Stop either window with `Ctrl + C`.

### 7. Mode A — accounts and what to test

| Use | Email | Notes |
|---|---|---|
| Student (the only staging account for saving anything) | `r2u-staging-uiux-1@example.test` | Your own fictional student |
| Admin (view only) | `r2u-staging-admin@example.test` | Opens `/admin/dashboard`, "Access confirmed by the server" |

Passwords are shared privately by Iffah, never in Git. Keep the accounts file **outside** the project folder.

- **Student journey (verified on staging):** Dashboard → **Start Assessment** → choose interests → enter SPM results →
  **Continue to AI assessment** → **Skip for now** → recommendations → **View preparation plan** → Finish. Everything is
  saved only to your own `r2u-staging-uiux-1` account. Tip: when no programme matches your interests, the plan buttons
  are inside the collapsed sections ("Explore other programmes", ...).
- **Admin:** look at every page; saving is switched off on staging by design — for changes use Mode B.
- The other `r2u-staging-...` students (`s1`–`s7`, `n1`–`n3`) are regression fixtures: look, but **do not** use them to
  save results, change profiles or move through the journey.
- Your Firebase **Console** access (Viewer) only lets you look at the staging project. It is **not** the app's admin.

---

## MODE B — Local Firebase emulator (full admin testing)

Everything runs on your laptop; nothing reaches the real staging project. The scripts are in `tools\uiux-emulator\`.
Run them **from the main `route2unikl-ai-system` folder**. They use no Google login and no key.

### 8.1 Start (every time): three NEW PowerShell windows, in this order

| Window | Command | Wait until you see |
|---|---|---|
| **B1 — emulators** | `powershell -ExecutionPolicy Bypass -File .\tools\uiux-emulator\1-start-emulators.ps1` | `All emulators ready!` |
| **B2 — backend** | `powershell -ExecutionPolicy Bypass -File .\tools\uiux-emulator\2-start-backend.ps1` | `Route2UniKL backend mode: emulator`, `Enabled capabilities: ... admin_catalogue_writes, account_actions ...` and `Uvicorn running on http://127.0.0.1:8000` |
| **B3 — website** | `powershell -ExecutionPolicy Bypass -File .\tools\uiux-emulator\3-start-website.ps1` | `emulator configuration validated` and `Local: http://127.0.0.1:5173/` |

Open **http://localhost:5173**. A red line "Running in emulator mode" at the bottom of the page is normal.

### 8.2 First time only: create the test data (a 4th window, once B1 and B2 are running)

```powershell
powershell -ExecutionPolicy Bypass -File .\tools\uiux-emulator\4-create-test-data.ps1
```

This creates, **only in your emulator**: the 2027 UniKL programme catalogue (35 programmes, built from the project's own
reviewed files and checked by the project's catalogue tool), one administrator, four fictional students and two
fictional announcements. It takes about a minute and is safe to run again: it only adds what is missing (for example
the `delete-me` student after you deleted it).

### 8.3 Check that everything works

```powershell
powershell -ExecutionPolicy Bypass -File .\tools\uiux-emulator\5-check-setup.ps1
```

Every line must say **[OK]**. "Catalogue compared ... changed by your own edits" is normal after you have tested.

### 8.4 Your emulator logins

```powershell
powershell -ExecutionPolicy Bypass -File .\tools\uiux-emulator\show-logins.ps1
```

| Account | Use |
|---|---|
| `uiux-emulator-admin@example.test` | Administrator: sign in at http://localhost:5173, you land on `/admin/dashboard` |
| `uiux-emulator-student-1@example.test`, `uiux-emulator-student-2@example.test` | SPM-leaver students |
| `uiux-emulator-student-3@example.test` | Form 4/5 student |
| `uiux-emulator-delete-me@example.test` | A student to delete in Manage Users (run 8.2 again to get it back) |

The passwords were generated on **your** laptop and are stored in
`C:\Users\<you>\route2unikl-emulator-uiux\private\emulator-logins.json` — outside the project, so Git never sees them.
They work **only** in the emulator (section 9).

### 8.5 Stop and restart

Stop B3 and B2 with `Ctrl + C`. Stop **B1 last** with `Ctrl + C` **once**, and wait until the window returns to the
prompt: that is when your test data is saved (in `C:\Users\<you>\route2unikl-emulator-uiux\emulator-data`).
Next time, start B1, B2 and B3 again: your data is loaded automatically and step 8.2 is not needed.

If you close B1 with the X instead, the changes since the last clean stop are lost — nothing worse: start B1, B2 and B3
and run step 8.2 again; it recreates whatever is missing with the same logins.

### 8.6 Reset to fresh test data

Stop B1, B2 and B3 first, then:

```powershell
powershell -ExecutionPolicy Bypass -File .\tools\uiux-emulator\reset-emulator-data.ps1     # type RESET
```

It deletes only the kit's own data in `C:\Users\<you>\route2unikl-emulator-uiux`. Then start B1, B2, B3 and run 8.2
again (you get new passwords).

---

## 9. Switching between the modes safely

- **Staging and emulator accounts are different.** They are two completely separate Firebase systems: `r2u-staging-...`
  accounts exist only in the staging project, `uiux-emulator-...` accounts only on your laptop. A password from one never
  works in the other — that is expected, not a bug.
- **Use separate windows.** Mode A: A1 (8001) + A2 (5174). Mode B: B1 + B2 (8000) + B3 (5173). The Mode A backend commands
  set `$env:` values that stay in that window: close the Mode A windows before starting Mode B (the Mode B scripts also
  clear those settings for their own programs and put the window back afterwards).
- The 5174 website talks only to 8001 (staging); the 5173 website talks only to 8000 (emulator). You may run both at once.
- Where am I? The emulator website shows the red "Running in emulator mode" line; the backend window says `mode: emulator`
  or `mode: staging`.

## 10. What you can change

**Free to improve:** layout, colours, fonts, spacing, responsiveness, accessibility (labels, focus, contrast).

- `frontend/src/index.css`, `frontend/src/App.css`
- `frontend/src/components/` (Header, Footer, Layout, Stepper, the student and admin UI components)
- the **look** (JSX markup and Tailwind classes) of the pages in `frontend/src/pages/`
- images in `frontend/public/` (tip: `logo1.svg` is 1.2 MB — a good optimisation task)

**Do not change** (ask Iffah first): `frontend/src/firebase.js`, `appCheckClient.js`, `main.jsx`,
`frontend/vite.config.js`, everything in `frontend/src/utils/` (login, access checks, journey progress, profile saving,
recommendations), `frontend/src/components/ProtectedAdminRoute.jsx`, `package.json`, `package-lock.json`, any
`*.test.js` file, and everything outside `frontend/` (`tools/uiux-emulator/`, `backend/`, `firestore.rules`,
`firebase.json`, `scripts/`, `docs/`, `CLAUDE.md`). On pages, change how things **look**, not what buttons do or which
data is loaded or saved.

## 11. Check your work before every push

From the `frontend` folder:

```powershell
npm run lint
node --test "src/**/*.test.js"
```

Lint must show no errors and every test must pass. Some tests read page files, so a failing test after a page change
usually means a button, condition or text the app relies on was changed — undo that part or ask Iffah.

## 12. Save and send your work

From the main `route2unikl-ai-system` folder:

```powershell
git status
git add -- frontend/src/<file-you-changed> frontend/src/<another-file>
git diff --cached --name-only      # only your UI files?
git commit -m "style(ui): <what you changed>"
git push origin feature/uiux-improvements
```

Then on GitHub: **Pull requests → New pull request**, base **`feature/student-module`** ← compare
**`feature/uiux-improvements`** → describe what you changed (screenshots help) → **Create pull request**.
Iffah reviews and tests it before merging.

**Never commit:** `.env`, `.env.staging.local`, `backend\.venv`, `frontend\node_modules`, any
`application_default_credentials.json`, the staging accounts file, or anything from
`C:\Users\<you>\route2unikl-emulator-uiux` (emulator data and logins). Never use `git add .`. If `git status` shows a
file you did not create on purpose, ask before adding it.

## 13. Common problems

| Problem | Fix |
|---|---|
| `running scripts is disabled on this system` | Use the full `powershell -ExecutionPolicy Bypass -File ...` commands shown; for npm use `npm.cmd ci` / `npm.cmd run lint` |
| `'python' / 'gcloud' / 'java' / 'firebase' is not recognized` | Install it (section 2), then restart VS Code |
| B1: `needs Java 21 or newer` | Install Java 21 (section 2), then open a **new** terminal |
| `Port 8080 / 9099 / 8000 / 5173 / 4400 is already in use` | Another window still runs it — close it, or find it with `Get-NetTCPConnection -LocalPort 8080` |
| B2: `The emulators are not running` | Start B1 first and wait for `All emulators ready!` |
| 8.2 stops with `REFUSED: ... registration limit was reached` | Stop B2 with Ctrl+C, start it again, run 8.2 again (nothing is duplicated) |
| 8.2 stops with another `REFUSED: ...` | Read the message: usually B1 or B2 is not running. If it says the logins file is missing but accounts exist: reset (8.6) |
| 8.3 shows `[PROBLEM]` | Check the window named in that line and start it again |
| Emulator sign-in says `Invalid email or password` | Use the password from `show-logins.ps1`, not a staging one; after a reset the passwords are new |
| Admin pages say changes are not available / read-only | You are on 5174 (staging) — use http://localhost:5173 with B1–B3 running |
| Website says **"Route2UniKL cannot start"** | Mode B: start it with `3-start-website.ps1`. Mode A: start it with `--mode staging` and check `frontend\.env.staging.local` |
| **"Can't reach the Route2UniKL server"** | The backend for that mode is not running (B2 for 5173, A1 for 5174) |
| Browser console shows a **CORS** error | Wrong pairing: 5173 must use 8000 (emulator), 5174 must use 8001 (staging) |
| A1: credential / service-account message | Check `ROUTE2UNIKL_SERVICE_ACCOUNT_PATH`; redo section 5.2 if the file is missing |
| gcloud: `Permission 'iam.serviceAccounts.getAccessToken' denied` | Sign in as **nuramrhrahman@gmail.com**; if just granted, wait a few minutes and retry |
| `auth/invalid-credential` on staging | Wrong password — copy it again carefully |
| "Your account can't access student data" | Tell Iffah |
| Assessment says "not configured" | Expected (no AI provider) — use **Skip for now** |
| Refreshing **Profile** stays on "Loading Profile..." | Known bug — open Profile from the header instead |
| After logging out, `/dashboard` or `/profile` do not send you to the login page | Known bug (a good first fix) |
