# UI/UX — Start Here

This guide gets the **whole** Route2UniKL system (website + backend, student and admin) running on your Windows laptop
against the **staging** Firebase project, so you can improve the design and test every page.
The commands were tested on a fresh clone. You do **not** need the Firebase Emulator or Docker.

## 1. The short version

| | |
|---|---|
| Your branch | `feature/uiux-improvements` |
| Your main folder | `frontend/` (React + Vite + Tailwind CSS) |
| Website | http://localhost:5174 (window 2) |
| Backend | http://127.0.0.1:8001 (window 1) — needed for the admin area, results, recommendations and plans |
| Firebase project | `route2unikl-staging` only (fictional data) — never production |
| Pull requests go into | `feature/student-module` |

**Not needed:** the Firebase Emulator (it is only for isolated developer tests) and Docker (`backend/Dockerfile` only
packages the backend for future cloud hosting).

## 2. Install once

Install these, then open VS Code → **Terminal → New Terminal** (PowerShell) and check the versions:

| Software | Check | Notes |
|---|---|---|
| [Git for Windows](https://git-scm.com/download/win) | `git --version` | |
| [VS Code](https://code.visualstudio.com) | | |
| [Node.js 22 LTS](https://nodejs.org) | `node --version` → v22.x | |
| [Python 3.12](https://www.python.org/downloads/) | `python --version` → 3.12.x | Tick **"Add python.exe to PATH"** during setup |
| [Google Cloud CLI](https://cloud.google.com/sdk/docs/install) | `gcloud --version` | Close and reopen VS Code after installing |

## 3. Download the project

```powershell
git clone --branch feature/uiux-improvements https://github.com/tsilyba/route2unikl-ai-system.git
cd route2unikl-ai-system
git status          # must say: On branch feature/uiux-improvements
```

## 4. Website setup (once)

```powershell
cd frontend
npm ci
```

Iffah sends you a small text file privately (10 lines, public Firebase web settings for the **staging** project).
In VS Code: Explorer → `frontend` folder → **New File** → name it exactly **`.env.staging.local`** → paste the 10 lines →
save. Then check Git ignores it (inside `frontend`):

```powershell
git check-ignore -v .env.staging.local     # must print: frontend/.gitignore:15:*.local   .env.staging.local
```

Never create a file named just `.env`, never commit this file, never paste it into GitHub or a group chat.

## 5. Backend setup (once)

From the main `route2unikl-ai-system` folder:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pip check        # must say: No broken requirements found.
```

(If `python --version` is not 3.12 but you have the `py` launcher, use `py -3.12 -m venv .venv` instead.)
The `backend\.venv` folder is ignored by Git — never add it.

## 6. Backend login without keys (once)

The backend uses a staging-only Google service account, **`staging-uiux-backend@route2unikl-staging.iam.gserviceaccount.com`**,
which can only read and write the staging Firestore data and read staging sign-in accounts. You never download a key:
your own Google account (**nuramrhrahman@gmail.com**) is allowed to "act as" it until 10 Jan 2027.

Run this in PowerShell (a browser opens: sign in as **nuramrhrahman@gmail.com** and click **Allow**):

```powershell
$env:CLOUDSDK_CONFIG = "$HOME\route2unikl-staging-uiux-backend"
gcloud auth application-default login --impersonate-service-account=staging-uiux-backend@route2unikl-staging.iam.gserviceaccount.com
Remove-Item Env:CLOUDSDK_CONFIG
```

This creates `C:\Users\<you>\route2unikl-staging-uiux-backend\application_default_credentials.json` — **outside** the
project folder. Do not move it into the project, do not share it, and never create or download a service-account
key. If gcloud suggests setting a "quota project", skip it.

## 7. Start the system (every time) — two PowerShell windows

**Window 1 — backend** (from the `backend` folder):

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

You should see `Route2UniKL backend mode: staging (LOCAL STAGING ...)`, `Allowed browser origins: 2`,
`Enabled capabilities: structured_recommendations`, `Firebase successfully connected!` and
`Uvicorn running on http://127.0.0.1:8001`. Check: http://127.0.0.1:8001/api/health/ready shows `{"status":"ready"}`.
No AI keys are set — that is intentional.

**Window 2 — website** (from the `frontend` folder):

```powershell
node .\node_modules\vite\bin\vite.js --mode staging --host=127.0.0.1 --port=5174 --strictPort
```

It must say **"staging configuration validated"**. Open **http://localhost:5174**.

To stop either one: click its window → `Ctrl + C` → `Y`.

## 8. Accounts (passwords are shared privately by Iffah, never in Git)

| Use | Email | Notes |
|---|---|---|
| Student testing (and the only account for **write** tests) | `r2u-staging-uiux-1@example.test` | Your own fictional student |
| Admin testing | `r2u-staging-admin@example.test` | Opens `/admin/dashboard`, shows "Access confirmed by the server" |

- Keep Iffah's accounts file **outside** the project folder and never `git add` it.
- The other fictional students (`r2u-staging-s1` … `s7`, `n1` … `n3`) are reference fixtures for regression tests:
  you may look at them, but **do not** use them to save results, change profiles or move through the journey.
- Your Firebase **Console** access (Viewer) only lets you look at the staging project. It is **not** the same as the
  app's admin account: admin rights in the app come only from the admin account above.

## 9. What you can test

**Student** (as `r2u-staging-uiux-1`), verified: Dashboard, Programs, Announcements, Profile, Logout.
Also possible, saving only to **your own** test account: Edit Profile, choosing interests, entering academic results,
Recommendations and the Preparation Plan. These have not yet been rehearsed end-to-end in this setup — if one fails,
note the message and tell Iffah.

**Admin** (as `r2u-staging-admin`), verified: Dashboard, Manage Users, Manage Programmes, Programme Criteria,
System Information, Change History, Logout — **view only**. Programme Drafts and Preparatory Resources were not opened in
the rehearsal; they are view-only too. Saving programme or account changes is switched off on staging by design.

**Not available:** the AI assessment says "not configured" (no AI provider on staging) — use **Skip for now**.
Registration and Delete Account are not available on staging.

**Known bugs (good first fixes!):**
- Refreshing the **Profile** page leaves it on "Loading Profile...". Workaround: go to Dashboard and click **Profile**.
- After logging out, opening `/dashboard` or `/profile` does not send you back to the login page.

## 10. What you can change

**Free to improve:** layout, colours, fonts, spacing, responsiveness, accessibility (labels, focus, contrast).

- `frontend/src/index.css`, `frontend/src/App.css`
- `frontend/src/components/` (Header, Footer, Layout, Stepper, the student and admin UI components)
- the **look** (JSX markup and Tailwind classes) of the pages in `frontend/src/pages/`
- images in `frontend/public/` (tip: `logo1.svg` is 1.2 MB — a good optimisation task)

**Do not change** (ask Iffah first): `frontend/src/firebase.js`, `appCheckClient.js`, `main.jsx`,
`frontend/vite.config.js`, everything in `frontend/src/utils/` (login, access checks, journey progress, profile saving,
recommendations), `frontend/src/components/ProtectedAdminRoute.jsx`, `package.json`, `package-lock.json`, any
`*.test.js` file, and everything outside `frontend/` (`backend/`, `firestore.rules`, `firebase.json`, `scripts/`,
`docs/`, `CLAUDE.md`). On pages, change how things **look**, not what buttons do or which data is loaded or saved.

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

Never use `git add .`; never commit `.env.staging.local`, `backend\.venv`, the accounts file or the credential file.

Then on GitHub: **Pull requests → New pull request**, base **`feature/student-module`** ← compare
**`feature/uiux-improvements`** → describe what you changed (screenshots help) → **Create pull request**.
Iffah reviews and tests it before merging.

## 13. Common problems

| Problem | Fix |
|---|---|
| Website says **"Route2UniKL cannot start"** | Start it with `--mode staging`; the file must be named `.env.staging.local` and sit in `frontend\` |
| "cannot start" names a `VITE_STAGING_…` setting | A line is missing or mistyped — paste Iffah's file again |
| **"Can't reach the Route2UniKL server"** | Window 1 (backend) is not running, or not on port 8001 — start it (section 7) |
| Backend stops with a credential / service-account message | Check `ROUTE2UNIKL_SERVICE_ACCOUNT_PATH` and the service-account email; redo section 6 if the file is missing |
| Backend complains about the project | `ROUTE2UNIKL_STAGING_PROJECT_ID` must be exactly `route2unikl-staging` |
| gcloud: `Permission 'iam.serviceAccounts.getAccessToken' denied` | Sign in as **nuramrhrahman@gmail.com**; if just granted, wait a few minutes and retry |
| Browser console shows a **CORS** error | The website must run on **5174** and the backend's `ROUTE2UNIKL_CORS_ORIGINS` must list 5174 |
| `Port 5174 / 8001 is already in use` | Close the other window running it |
| `'python' is not recognized` | Install Python 3.12 with "Add python.exe to PATH", then restart VS Code |
| `'gcloud' is not recognized` | Install the Google Cloud CLI, then restart VS Code |
| `running scripts is disabled on this system` | Use `npm.cmd ci` / `npm.cmd run lint` instead |
| `auth/invalid-credential` | Wrong password — copy it again carefully |
| "Your account can't access student data" | Tell Iffah |
| Assessment says "not configured" | Expected — no AI on staging; use **Skip for now** |
| Admin save buttons say unavailable | Expected — writes are switched off on staging |
| Profile stuck on "Loading Profile..." | Known bug — open Profile from the header instead of refreshing |
