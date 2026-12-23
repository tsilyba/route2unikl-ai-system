"""tools/uiux-emulator/check_emulator.py - read-only setup check for the LOCAL emulator kit (run by 5-check-setup.ps1).
Signs in to the Auth EMULATOR as the fictional administrator and one fictional student (passwords from the private
logins file, never printed) and checks: backend ready, administrator accepted, student refused, admin write routes
mounted, catalogue state (the reviewed release tool's own classification), website reachable. Writes nothing to the
emulators except the release tool's plan file in the kit's catalogue folder.
   python ../tools/uiux-emulator/check_emulator.py --logins F --catalogue-dir D --backend URL --frontend URL --auth-port N
"""
import argparse
import datetime
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

PROJECT = "demo-route2unikl"


# Local calls only, never through a configured proxy (they carry the fictional accounts' passwords and tokens).
LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def http(method, url, body=None, token=None):
    if not url.startswith("http://127.0.0.1:"):
        return 0, f"refused: not a local 127.0.0.1 address: {url}"
    headers = {"Content-Type": "application/json"} if body is not None else {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(), headers=headers, method=method)
    try:
        with LOCAL.open(req, timeout=30) as r:
            raw = r.read().decode(errors="replace")
            try:
                return r.status, json.loads(raw or "null")
            except ValueError:
                return r.status, None
    except urllib.error.HTTPError as e:
        return e.code, None
    except OSError as e:
        return 0, str(e)


def main():
    p = argparse.ArgumentParser()
    for name in ("--logins", "--catalogue-dir", "--backend", "--frontend", "--auth-port"):
        p.add_argument(name, required=True)
    a = p.parse_args()
    if os.environ.get("ROUTE2UNIKL_FIREBASE_MODE") != "emulator" or os.environ.get("ROUTE2UNIKL_EMULATOR_PROJECT_ID") != PROJECT:
        print("REFUSED: emulator mode for demo-route2unikl only"); sys.exit(2)
    results = []
    def check(name, ok, detail=""):
        results.append((name, bool(ok), detail))
    status, body = http("GET", f"{a.backend}/api/health/ready")
    check("Backend is running and connected to the emulators", status == 200, f"HTTP {status}")
    logins = json.loads(Path(a.logins).read_text(encoding="utf-8"))
    accounts = {x["label"]: x for x in logins["accounts"]}
    def sign_in(label):
        url = f"http://127.0.0.1:{a.auth_port}/identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key=demo-api-key"
        s, b = http("POST", url, {"email": accounts[label]["email"], "password": accounts[label]["password"], "returnSecureToken": True})
        return b["idToken"] if s == 200 else None
    admin = sign_in("admin")
    check("Emulator administrator can sign in", admin is not None, accounts["admin"]["email"])
    s, _ = http("GET", f"{a.backend}/api/admin/verify", token=admin) if admin else (0, None)
    check("The backend accepts the administrator (claim + active access record)", s == 200, f"HTTP {s}")
    student, used = None, None
    for label in ("student-1", "student-2", "student-3", "delete-me"):
        student = sign_in(label) if label in accounts else None
        if student:
            used = accounts[label]["email"]
            break
    s2, _ = http("GET", f"{a.backend}/api/admin/verify", token=student) if student else (0, None)
    check("A student is refused admin access", s2 == 403,
          f"HTTP {s2} ({used})" if student else "no test student could sign in: run 4-create-test-data.ps1 again")
    s3, spec = http("GET", f"{a.backend}/openapi.json")
    writes = [f"{m.upper()} {path}" for path, ops in (spec or {}).get("paths", {}).items() for m in ops if m in ("post", "put", "patch", "delete")]
    groups = {"account actions": "/api/admin/users/", "announcements": "/api/admin/system/announcements",
              "programme drafts": "/api/admin/programme-drafts", "programmes": "/api/admin/programs/"}
    for label, prefix in groups.items():
        n = len([w for w in writes if prefix in w])
        check(f"Admin {label} changes are switched on", n > 0, f"{n} write routes")
    if admin:
        s4, progs = http("GET", f"{a.backend}/api/admin/programs", token=admin)
        items = (progs or {}).get("items", []) if isinstance(progs, dict) else []
        counts = {}
        for it in items:
            counts[it.get("status")] = counts.get(it.get("status"), 0) + 1
        check("Programme catalogue is loaded", s4 == 200 and len(items) >= 35, f"{len(items)} programmes {counts}")
        s5, ann = http("GET", f"{a.backend}/api/admin/system/announcements", token=admin)
        check("Announcements are available", s5 == 200, f"{len((ann or {}).get('items', []))} announcements")
    plan_file = Path(a.catalogue_dir) / f"check-{datetime.datetime.now(datetime.timezone.utc):%Y%m%dT%H%M%S%fZ}.json"
    proc = subprocess.run([sys.executable, "-m", "scripts.catalogue_2027_release", "plan", "--mode", "emulator", "--project", PROJECT,
                           "--database", "(default)", "--plan-out", str(plan_file)], capture_output=True, text=True, timeout=300)
    try:
        outcome = json.loads(proc.stdout).get("outcome")
    except ValueError:
        outcome = "unreadable"
    results.append(("Catalogue compared with the accepted 2027 catalogue (information)", True,
                    "identical" if outcome == "already_migrated" else f"{outcome}: changed by your own edits (expected after testing)"))
    s6, _ = http("GET", a.frontend)
    check("Website is running", s6 == 200, a.frontend)
    width = max(len(r[0]) for r in results)
    for name, ok, detail in results:
        print(f"  [{'OK' if ok else 'PROBLEM'}] {name.ljust(width)}  {detail}")
    failed = [r for r in results if not r[1]]
    if failed:
        print(f"\n{len(failed)} check(s) failed: see the PROBLEM lines (UIUX_START_HERE.md, 'Common problems').")
    else:
        print(f"\nAll checks passed. Sign in at {a.frontend} with the administrator from show-logins.ps1.")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
