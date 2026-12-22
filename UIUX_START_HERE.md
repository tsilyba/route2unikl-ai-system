# UI/UX — Start Here

Welcome! This guide gets the Route2UniKL web app running on your Windows laptop so you can improve the design.
Every command below was tested on a fresh clone. You do **not** need Firebase, Python or Docker.

## 1. The short version

| | |
|---|---|
| Your branch | `feature/uiux-improvements` |
| Your folder | `frontend/` (React + Vite + Tailwind CSS) |
| Pull requests go into | `feature/student-module` |
| Test website | real **staging** Firebase (fictional data only) — never production |

## 2. Install once

Install [Git for Windows](https://git-scm.com/download/win), [Node.js 22 LTS](https://nodejs.org) and
[VS Code](https://code.visualstudio.com). Then open VS Code → **Terminal → New Terminal** and check:

```powershell
git --version
node --version     # must show v22.x
npm --version
```

## 3. Download the project and install packages

```powershell
git clone --branch feature/uiux-improvements https://github.com/tsilyba/route2unikl-ai-system.git
cd route2unikl-ai-system
git status          # must say: On branch feature/uiux-improvements
cd frontend
npm ci
```

`npm ci` installs exactly the versions in `package-lock.json`. Never edit `package.json` or `package-lock.json`.

## 4. Staging configuration (once)

Iffah sends you a small text file privately (10 lines, public Firebase web settings for the **staging** project).

1. In VS Code: Explorer → `frontend` folder → **New File** → name it exactly **`.env.staging.local`**.
2. Paste the 10 lines from Iffah's file and save.
3. Check Git ignores it (run inside `frontend`):

   ```powershell
   git check-ignore -v .env.staging.local     # must print: frontend/.gitignore:15:*.local   .env.staging.local
   ```

Never create a file named just `.env`, never commit this file, and never paste its contents into GitHub or a group
chat.

## 5. Run the website

From the `frontend` folder:

```powershell
node .\node_modules\vite\bin\vite.js --mode staging --host=127.0.0.1 --port=5174 --strictPort
```

The terminal must say **"staging configuration validated"**. Open **http://localhost:5174**.

To stop it: click the terminal → `Ctrl + C` → `Y`.

## 6. Log in

- Email: `r2u-staging-uiux-1@example.test`
- Password: Iffah gives it to you **separately and privately**. It is never stored in Git or in any project file.
- Do not use **Register** (not available on staging) and do not click **Delete Account**.

## 7. What works on your laptop

| Works now (staging Firestore) | Needs Iffah's backend (errors on your laptop are normal) |
|---|---|
| Login, Logout | Academic results (after **Start Assessment**) |
| Dashboard | Assessment |
| Programs (all programmes) | Recommendations |
| Profile (open it with the header link), Edit Profile | Preparation Plan |
| Desktop and mobile layout (F12 → device toolbar) | Announcements |

Iffah tests the backend pages with your changes on her laptop.

**Known bugs (good first fixes!):**
- Refreshing the **Profile** page leaves it on "Loading Profile...". Workaround: go to Dashboard and click **Profile**.
- After logging out, opening `/dashboard` or `/profile` does not send you back to the login page.

## 8. What you can change

**Free to improve:** layout, colours, fonts, spacing, responsiveness, accessibility (labels, focus, contrast).

- `frontend/src/index.css`, `frontend/src/App.css`
- `frontend/src/components/` (Header, Footer, Layout, Stepper, the student and admin UI components)
- the **look** (JSX markup and Tailwind classes) of the pages in `frontend/src/pages/`
- images in `frontend/public/` (tip: `logo1.svg` is 1.2 MB — a good optimisation task)

**Do not change** (ask Iffah first):

- `frontend/src/firebase.js`, `appCheckClient.js`, `main.jsx`, `frontend/vite.config.js`
- everything in `frontend/src/utils/` (login, access checks, journey progress, profile saving, recommendations)
- `frontend/src/components/ProtectedAdminRoute.jsx`
- `package.json`, `package-lock.json`, any `*.test.js` file
- everything outside `frontend/`: `backend/`, `firestore.rules`, `firebase.json`, `scripts/`, `docs/`, `CLAUDE.md`

On pages, change how things **look**, not what buttons do or which data is loaded or saved.

## 9. Files you can ignore

- `backend/` — the Python server. `backend/Dockerfile` packages it for future cloud hosting; you never need Docker.
- `scripts/`, `docs/`, `firestore-tests/`, `firestore.rules`, `firebase.json`, `CLAUDE.md` — developer and release files.

## 10. Check your work before every push

From the `frontend` folder:

```powershell
npm run lint
node --test "src/**/*.test.js"
```

Lint must show no errors and every test must pass. Some tests read page files, so a failing test after a page
change usually means a button, condition or text the app relies on was changed — undo that part or ask Iffah.

## 11. Save and send your work

From the main `route2unikl-ai-system` folder:

```powershell
git status
git add -- frontend/src/<file-you-changed> frontend/src/<another-file>
git diff --cached --name-only      # only your UI files?
git commit -m "style(ui): <what you changed>"
git push origin feature/uiux-improvements
```

Never use `git add .` and never commit `.env.staging.local`.

Then on GitHub: **Pull requests → New pull request**, base **`feature/student-module`** ← compare
**`feature/uiux-improvements`** → describe what you changed (screenshots help) → **Create pull request**.
Iffah reviews and tests it before merging.

## 12. Common problems

| Problem | Fix |
|---|---|
| Page says **"Route2UniKL cannot start"** | Start with `--mode staging`; the file must be named `.env.staging.local` and sit in `frontend\` |
| "cannot start" names a `VITE_STAGING_…` setting | A line is missing or mistyped — paste Iffah's file again |
| `Port 5174 is already in use` | Close the other terminal running the website |
| `running scripts is disabled on this system` | Use `npm.cmd ci` (and `npm.cmd run lint`) instead |
| `'node' is not recognized` | Install Node.js 22 LTS, then restart VS Code |
| `auth/invalid-credential` | Wrong password — copy it again carefully |
| "Your account can't access student data" | Tell Iffah |
| Profile stuck on "Loading Profile..." | Known bug (section 7) — open Profile from the header instead of refreshing |
