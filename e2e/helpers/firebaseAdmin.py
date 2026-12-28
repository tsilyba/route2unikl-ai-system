"""
Firebase Admin SDK helper for Playwright E2E tests on route2unikl.
Creates disposable e2e-*@route2unikl.test accounts before the suite runs,
and completely deletes all disposable accounts and test documents in teardown.
NEVER modifies or deletes any pre-existing user account.
"""
import json
import os
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path

import firebase_admin
from firebase_admin import auth, credentials, firestore

REPO_ROOT = Path(__file__).resolve().parents[2]
SA_PATH = REPO_ROOT / "backend" / "serviceAccountKey.json"
STATE_PATH = REPO_ROOT / "e2e" / ".e2e-state.json"

E2E_PREFIX = "e2e-"
E2E_DOMAIN = "@route2unikl.test"


def init_firebase():
    if not firebase_admin._apps:
        cred = credentials.Certificate(str(SA_PATH))
        firebase_admin.initialize_app(cred)
    return firestore.client()


def is_e2e_email(email: str | None) -> bool:
    if not email:
        return False
    lower = email.lower()
    return lower.startswith(E2E_PREFIX) and lower.endswith(E2E_DOMAIN)


def _create_user(db, *, email: str, password: str, name: str, role: str, is_admin: bool = False):
    user = auth.create_user(
        email=email,
        password=password,
        display_name=name,
        email_verified=True,
        disabled=False,
    )
    if is_admin:
        auth.set_custom_user_claims(user.uid, {"admin": True})

    now = datetime.now(timezone.utc)
    db.collection("users").document(user.uid).set(
        {
            "uid": user.uid,
            "name": name,
            "email": email,
            "role": "admin" if is_admin else role,
            "interests": ["Computing & ICT", "Engineering Technology"] if not is_admin else [],
            "createdAt": now,
            "updatedAt": now,
        }
    )
    db.collection("account_access").document(user.uid).set(
        {
            "state": "active",
            "version": 0,
        }
    )
    return {"uid": user.uid, "email": email, "password": password, "name": name, "role": role}


def cmd_setup():
    db = init_firebase()
    # Clean any stale e2e accounts from a prior aborted run first
    _cleanup_all_e2e(db, quiet=True)

    run_id = secrets.token_hex(4)
    password = f"E2ePass!{secrets.token_hex(4)}"

    spm = _create_user(
        db,
        email=f"e2e-spm-{run_id}{E2E_DOMAIN}",
        password=password,
        name="E2E SPM Student",
        role="spm_leaver",
    )
    form45 = _create_user(
        db,
        email=f"e2e-form45-{run_id}{E2E_DOMAIN}",
        password=password,
        name="E2E Form45 Student",
        role="form_4_5",
    )
    managed = _create_user(
        db,
        email=f"e2e-managed-{run_id}{E2E_DOMAIN}",
        password=password,
        name="E2E Managed Student",
        role="spm_leaver",
    )
    admin = _create_user(
        db,
        email=f"e2e-admin-{run_id}{E2E_DOMAIN}",
        password=password,
        name="E2E Test Admin",
        role="admin",
        is_admin=True,
    )

    state = {
        "runId": run_id,
        "spm": spm,
        "form45": form45,
        "managed": managed,
        "admin": admin,
    }
    STATE_PATH.write_text(json.dumps(state, indent=2), encoding="utf-8")
    print(json.dumps({"ok": True, "runId": run_id, "created": 4}))


def _delete_user_docs(db, uid: str):
    for col in ("users", "account_access", "results", "ocr_consents", "legacy_archive"):
        db.collection(col).document(uid).delete()
    for col in ("assessment_sessions", "ai_assessments"):
        for field in ("userId", "uid"):
            for snap in db.collection(col).where(field, "==", uid).stream():
                snap.reference.delete()
        # Also delete doc keyed directly by uid if present
        db.collection(col).document(uid).delete()


def _cleanup_all_e2e(db, quiet: bool = False):
    deleted_uids = []
    e2e_admin_uids = set()
    page = auth.list_users()
    while page:
        for u in page.users:
            if is_e2e_email(u.email):
                if (u.custom_claims or {}).get("admin"):
                    e2e_admin_uids.add(u.uid)
                deleted_uids.append(u.uid)
        page = page.get_next_page()

    for uid in deleted_uids:
        _delete_user_docs(db, uid)
        try:
            auth.delete_user(uid)
        except Exception:
            pass

    # Clean up any leftover users/{uid} docs with e2e emails even if Auth user was deleted during test
    for snap in db.collection("users").stream():
        data = snap.to_dict() or {}
        if is_e2e_email(data.get("email")):
            _delete_user_docs(db, snap.id)

    # Clean up temporary E2E programme drafts & code claims
    for snap in db.collection("programme_drafts").stream():
        if snap.id.startswith("e2e-"):
            snap.reference.delete()
    for snap in db.collection("programme_code_claims").stream():
        if snap.id.upper().startswith("E2E"):
            snap.reference.delete()

    # Clean up temporary E2E announcements
    for snap in db.collection("announcements").stream():
        data = snap.to_dict() or {}
        title = str(data.get("title") or "")
        if title.startswith("[E2E]"):
            snap.reference.delete()

    if STATE_PATH.exists():
        try:
            STATE_PATH.unlink()
        except OSError:
            pass

    remaining = sum(1 for _ in auth.list_users().iterate_all())
    if not quiet:
        print(json.dumps({"ok": True, "deletedUsers": len(deleted_uids), "remainingAuthUsers": remaining}))


def cmd_cleanup():
    db = init_firebase()
    _cleanup_all_e2e(db, quiet=False)


def cmd_reset_student(uid: str):
    db = init_firebase()
    for col in ("results", "ocr_consents", "legacy_archive"):
        db.collection(col).document(uid).delete()
    for col in ("assessment_sessions", "ai_assessments"):
        for field in ("userId", "uid"):
            for snap in db.collection(col).where(field, "==", uid).stream():
                snap.reference.delete()
        db.collection(col).document(uid).delete()
    db.collection("users").document(uid).set(
        {"hasUploadedResults": False, "journeyStep": 1},
        merge=True,
    )
    print(json.dumps({"ok": True, "resetUid": uid}))


def cmd_seed_spm_results(uid: str):
    """Seeds a complete, confirmed SPM profile so downstream tests (AI/Recommendations) start clean."""
    db = init_firebase()
    now = datetime.now(timezone.utc)
    results = [
        {"subjectId": "BAHASA_MELAYU", "grade": "A"},
        {"subjectId": "BAHASA_INGGERIS", "grade": "A-"},
        {"subjectId": "SEJARAH", "grade": "B+"},
        {"subjectId": "MATEMATIK", "grade": "A"},
        {"subjectId": "MATEMATIK_TAMBAHAN", "grade": "B+"},
        {"subjectId": "FIZIK", "grade": "B"},
        {"subjectId": "KIMIA", "grade": "B"},
    ]
    db.collection("results").document(uid).set(
        {
            "userId": uid,
            "status": "manual_entry",
            "recordType": "SELF_REPORTED_SPM_RESULTS",
            "verificationMethod": "MANUAL_ENTRY",
            "updatedAt": now,
            "results": [
                {"subject": "Bahasa Melayu", "grade": "A"},
                {"subject": "Bahasa Inggeris", "grade": "A-"},
                {"subject": "Sejarah", "grade": "B+"},
                {"subject": "Matematik", "grade": "A"},
                {"subject": "Matematik Tambahan", "grade": "B+"},
                {"subject": "Fizik", "grade": "B"},
                {"subject": "Kimia", "grade": "B"},
            ],
            "academicProfile": {
                "schemaVersion": 1,
                "evidenceType": "actual_spm",
                "qualification": "SPM",
                "examYear": 2025,
                "intendedIntake": "NOT_YET_LISTED",
                "results": results,
                "declarationComplete": True,
                "source": "manual_entry",
                "revision": 1,
                "updatedAt": now,
            },
        }
    )
    db.collection("users").document(uid).set({"hasUploadedResults": True}, merge=True)
    print(json.dumps({"ok": True, "seededUid": uid}))


def cmd_seed_form45_results(uid: str):
    """Seeds a complete Form 4/5 current school grades profile for predictive guidance tests."""
    db = init_firebase()
    now = datetime.now(timezone.utc)
    results = [
        {"subjectId": "BAHASA_MELAYU", "grade": "A"},
        {"subjectId": "BAHASA_INGGERIS", "grade": "A-"},
        {"subjectId": "SEJARAH", "grade": "B+"},
        {"subjectId": "MATEMATIK", "grade": "A"},
        {"subjectId": "MATEMATIK_TAMBAHAN", "grade": "B+"},
        {"subjectId": "FIZIK", "grade": "B"},
        {"subjectId": "KIMIA", "grade": "B"},
    ]
    db.collection("results").document(uid).set(
        {
            "userId": uid,
            "status": "manual_entry",
            "recordType": "PREDICTED_GRADES",
            "verificationMethod": "MANUAL_ENTRY",
            "updatedAt": now,
            "results": [
                {"subject": "Bahasa Melayu", "grade": "A"},
                {"subject": "Bahasa Inggeris", "grade": "A-"},
                {"subject": "Sejarah", "grade": "B+"},
                {"subject": "Matematik", "grade": "A"},
                {"subject": "Matematik Tambahan", "grade": "B+"},
                {"subject": "Fizik", "grade": "B"},
                {"subject": "Kimia", "grade": "B"},
            ],
            "academicProfile": {
                "schemaVersion": 1,
                "evidenceType": "current_school_grades",
                "qualification": "SPM",
                "examYear": 2027,
                "intendedIntake": "NOT_YET_LISTED",
                "results": results,
                "declarationComplete": True,
                "source": "manual_entry",
                "revision": 1,
                "updatedAt": now,
            },
        }
    )
    db.collection("users").document(uid).set({"hasUploadedResults": True}, merge=True)
    print(json.dumps({"ok": True, "seededForm45Uid": uid}))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "setup":
        cmd_setup()
    elif cmd == "cleanup":
        cmd_cleanup()
    elif cmd == "reset-student" and len(sys.argv) > 2:
        cmd_reset_student(sys.argv[2])
    elif cmd == "seed-spm-results" and len(sys.argv) > 2:
        cmd_seed_spm_results(sys.argv[2])
    elif cmd == "seed-form45-results" and len(sys.argv) > 2:
        cmd_seed_form45_results(sys.argv[2])
    else:
        print("Usage: firebaseAdmin.py [setup|cleanup|reset-student <uid>|seed-spm-results <uid>|seed-form45-results <uid>]", file=sys.stderr)
        sys.exit(2)
