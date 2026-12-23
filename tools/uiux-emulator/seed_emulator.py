"""tools/uiux-emulator/seed_emulator.py - fictional test data for the LOCAL emulator (run by 4-create-test-data.ps1).

EMULATOR ONLY: refuses anything but ROUTE2UNIKL_FIREBASE_MODE=emulator, the demo project demo-route2unikl and loopback
emulator hosts with no Google credential (checked here AND by core/firebase.py before any client exists).
Create-only and repeatable: what already exists is checked and left alone; nothing is ever updated or deleted.

1. Programme catalogue (only if `programs` is EMPTY): the committed legacy catalogue, exactly as the reviewed disposable
   rehearsal loads it (scripts.migrate_catalogue_2027_emulator.load_baseline(): the retired JSON, no status), then the
   reviewed release tool (scripts/catalogue_2027_release.py, emulator mode) plans and applies the approved 2027
   transformation and verifies the result against the accepted catalogue fingerprint. Nothing is invented: the tool
   refuses any source that is not exactly the committed legacy catalogue.
2. Accounts: one administrator (runbook section 6: Auth account, account-access record through
   services.account_access_service.provision_access_record, then the claim {"admin": true}) and four students
   registered through the backend's own registration endpoint (POST /api/account/register).
   Passwords are generated with `secrets` and written ONCE to the private logins file (outside the repository),
   never printed by this script.
3. Two fictional announcements (one published, one draft) created as the administrator through the admin API.

   python ../tools/uiux-emulator/seed_emulator.py --logins <file> --catalogue-dir <dir> --backend <url> --auth-port N
   (from backend/, with the emulator environment set by 4-create-test-data.ps1)
"""
import argparse
import copy
import datetime
import json
import os
import secrets
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

PROJECT = "demo-route2unikl"
BACKEND_DIR = Path.cwd()
REPO = BACKEND_DIR.parent
ADMIN = {"label": "admin", "email": "uiux-emulator-admin@example.test", "name": "Emulator Admin (fictional)", "role": "administrator"}
STUDENTS = [
    {"label": "student-1", "email": "uiux-emulator-student-1@example.test", "name": "Emulator Student One", "role": "spm_leaver"},
    {"label": "student-2", "email": "uiux-emulator-student-2@example.test", "name": "Emulator Student Two", "role": "spm_leaver"},
    {"label": "student-3", "email": "uiux-emulator-student-3@example.test", "name": "Emulator Student Three", "role": "form_4_5"},
    {"label": "delete-me", "email": "uiux-emulator-delete-me@example.test", "name": "Emulator Delete Me", "role": "spm_leaver"},
]
ANNOUNCEMENTS = [
    ("Welcome to the emulator (fictional)", "This announcement exists only in your local emulator. It is published, so students see it.", True),
    ("Draft example (fictional)", "A draft: students do not see it until it is published.", False),
]


def refuse(message):
    print(f"REFUSED: {message}")
    sys.exit(2)


def guard():
    env = os.environ
    if env.get("ROUTE2UNIKL_FIREBASE_MODE") != "emulator" or env.get("ROUTE2UNIKL_EMULATOR_PROJECT_ID") != PROJECT:
        refuse("this tool runs only in emulator mode for demo-route2unikl")
    for name in ("FIREBASE_AUTH_EMULATOR_HOST", "FIRESTORE_EMULATOR_HOST"):
        if not str(env.get(name, "")).startswith("127.0.0.1:"):
            refuse(f"{name} must be a 127.0.0.1 emulator address")
    for name in ("GOOGLE_APPLICATION_CREDENTIALS", "ROUTE2UNIKL_SERVICE_ACCOUNT_PATH", "ROUTE2UNIKL_STAGING_PROJECT_ID"):
        if env.get(name):
            refuse(f"{name} is set: a real Firebase setting must not be present")
    if not (BACKEND_DIR / "main.py").exists():
        refuse("run from the backend folder")


# Local calls only, never through a configured proxy (they carry the fictional accounts' passwords and tokens).
LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def http(method, url, body=None, token=None):
    if not url.startswith("http://127.0.0.1:"):
        refuse(f"only local 127.0.0.1 addresses are used: {url}")
    headers = {"Content-Type": "application/json"} if body is not None else {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(), headers=headers, method=method)
    try:
        with LOCAL.open(req, timeout=30) as r:
            return r.status, json.loads(r.read().decode() or "null")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode() or "null")
        except ValueError:
            return e.code, None


def run_release(args):
    """The reviewed catalogue tool, emulator mode; returns its JSON outcome."""
    proc = subprocess.run([sys.executable, "-m", "scripts.catalogue_2027_release", *args], cwd=BACKEND_DIR,
                          capture_output=True, text=True, timeout=600)
    try:
        return json.loads(proc.stdout)
    except ValueError:
        return {"outcome": "unreadable", "exit": proc.returncode, "stderr_tail": proc.stderr[-400:]}


def seed_catalogue(db, catalogue_dir):
    from scripts import migrate_catalogue_2027_emulator as planner
    existing = list(db.collection("programs").limit(1).stream())
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    catalogue_dir.mkdir(parents=True, exist_ok=True)
    plan_file = catalogue_dir / f"plan-{stamp}.json"
    common = ["--mode", "emulator", "--project", PROJECT, "--database", "(default)"]
    records = None
    if not existing:
        records = planner.load_baseline()                    # the committed legacy catalogue (retired JSON, no status)
        batch = db.batch()
        for record in records:
            batch.create(db.collection("programs").document(record["program_id"]), copy.deepcopy(record))
        batch.commit()
    plan = run_release(["plan", *common, "--plan-out", str(plan_file)])
    outcome = plan.get("outcome")
    if outcome == "already_migrated":
        return {"catalogue": "kept", "state": outcome, "note": "the accepted 2027 catalogue, unchanged"}
    if outcome != "planned":                                  # not the exact legacy source: never touched
        if existing:
            return {"catalogue": "kept", "state": outcome,
                    "note": "changed since it was loaded (your own edits); reset the emulator data to start again"}
        refuse(f"the catalogue release plan was not created: {json.dumps(plan)[:600]}")
    fingerprint = json.loads(plan_file.read_text(encoding="utf-8"))["plan_fingerprint"]
    (catalogue_dir / "backups").mkdir(parents=True, exist_ok=True)   # the release tool keeps its lossless backup here
    applied = run_release(["apply", *common, "--plan", str(plan_file), "--approve-plan-fingerprint", fingerprint,
                           "--confirm-project", PROJECT, "--confirm-database", "(default)",
                           "--backup-dir", str(catalogue_dir / "backups")])
    if applied.get("outcome") != "committed_verified":
        refuse(f"the 2027 catalogue was not applied and verified: {json.dumps(applied)[:600]}")
    return {"catalogue": "created", "legacy_records_loaded": len(records) if records else "already present",
            "release_outcome": applied["outcome"]}


def load_or_create_logins(path, any_account_exists):
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
        return {a["label"]: a for a in data["accounts"]}, False
    if any_account_exists:
        refuse("test accounts exist but the logins file is missing: their passwords are unknown. Run reset-emulator-data.ps1 and start again.")
    path.parent.mkdir(parents=True, exist_ok=True)
    accounts = [{**a, "password": secrets.token_urlsafe(15)} for a in [ADMIN, *STUDENTS]]
    doc = {"warning": "EMULATOR ONLY - fictional local test accounts for demo-route2unikl. These do NOT work on staging.",
           "project": PROJECT, "website": "http://localhost:5173", "accounts": accounts}
    with open(path, "x", encoding="utf-8") as f:                  # create-new: never overwrites
        json.dump(doc, f, indent=1)
    return {a["label"]: a for a in accounts}, True


def seed_accounts(auth_module, logins_path, backend):
    from services import account_access_service as access
    def lookup(email):
        try:
            return auth_module.get_user_by_email(email)
        except auth_module.UserNotFoundError:
            return None
    existing = {a["label"]: lookup(a["email"]) for a in [ADMIN, *STUDENTS]}
    logins, created_file = load_or_create_logins(logins_path, any(existing.values()))
    report = {"logins_file": "created" if created_file else "reused"}
    admin = existing["admin"]
    if admin is None:
        admin = auth_module.create_user(email=ADMIN["email"], password=logins["admin"]["password"], display_name=ADMIN["name"])
        report["admin"] = "created"
    else:
        report["admin"] = "existed"
    result = access.provision_access_record(admin.uid)        # create-only; an existing record is returned unchanged
    report["admin_access_record"] = "created" if result.created else "existed"
    if (auth_module.get_user(admin.uid).custom_claims or {}).get("admin") is not True:
        auth_module.set_custom_user_claims(admin.uid, {"admin": True})
        report["admin_claim"] = "set"
    else:
        report["admin_claim"] = "existed"
    for s in STUDENTS:
        if existing[s["label"]] is not None:
            report[s["label"]] = "existed"
            continue
        status, body = http("POST", f"{backend}/api/account/register",
                            {"name": s["name"], "email": s["email"], "password": logins[s["label"]]["password"], "role": s["role"]})
        if status == 429:
            refuse("the backend's registration limit was reached (5 sign-ups per hour per backend run). Stop window 2 "
                   "with Ctrl+C, start 2-start-backend.ps1 again, then run this step again: nothing is duplicated.")
        if status != 201:
            refuse(f"registering {s['email']} answered {status}: {json.dumps(body)[:300]}")
        report[s["label"]] = "registered"
    return logins, report


def admin_token(auth_port, logins):
    url = f"http://127.0.0.1:{auth_port}/identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key=demo-api-key"
    status, body = http("POST", url, {"email": ADMIN["email"], "password": logins["admin"]["password"], "returnSecureToken": True})
    if status != 200:
        refuse(f"the emulator administrator could not sign in ({status})")
    return body["idToken"]


def seed_announcements(backend, token):
    path = f"{backend}/api/admin/system/announcements"
    status, body = http("GET", path, token=token)
    if status != 200:
        refuse(f"the admin announcements list answered {status} (is the administrator ready?)")
    titles = {i["title"] for i in body.get("items", [])}
    report = {}
    for title, text, publish in ANNOUNCEMENTS:
        if title in titles:
            report[title] = "existed"
            continue
        status, created = http("POST", path, {"title": title, "body": text}, token)
        if status != 200:
            refuse(f"creating an announcement answered {status}: {json.dumps(created)[:300]}")
        report[title] = "created as draft"
        if publish:
            _, listing = http("GET", path, token=token)
            item = next(i for i in listing["items"] if i["announcement_id"] == created["announcement_id"])
            status, _ = http("POST", f"{path}/{item['announcement_id']}/publish", {"expected_version": item["version"]}, token)
            report[title] = "created and published" if status == 200 else f"created; publish answered {status}"
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--logins", required=True)
    parser.add_argument("--catalogue-dir", required=True)
    parser.add_argument("--backend", required=True)
    parser.add_argument("--auth-port", required=True)
    args = parser.parse_args()
    guard()
    if not args.backend.startswith("http://127.0.0.1:") or not args.auth_port.isdigit():
        refuse("--backend must be http://127.0.0.1:<port> and --auth-port a number")
    sys.path.insert(0, str(BACKEND_DIR))
    from core import firebase as core_firebase
    db = core_firebase.initialize_firebase()                 # validates the emulator configuration first
    if core_firebase.initialized_config().project_id != PROJECT:
        refuse("the initialised project is not demo-route2unikl")
    from firebase_admin import auth as auth_module
    status, _ = http("GET", f"{args.backend}/api/health/ready")
    if status != 200:
        refuse(f"the backend at {args.backend} is not ready ({status}): start window 2 first")
    summary = {"catalogue": seed_catalogue(db, Path(args.catalogue_dir))}
    logins, summary["accounts"] = seed_accounts(auth_module, Path(args.logins), args.backend)
    summary["announcements"] = seed_announcements(args.backend, admin_token(args.auth_port, logins))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
