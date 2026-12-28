# backend/tests/test_assessment_service.py
"""
Student Batch 2: server-owned AI assessment sessions (services/assessment_service.py, services/assessment_providers.py,
routes/assessment.py /start, /submit, /current).

Run from the backend directory:
    python -m unittest tests.test_assessment_service -v

Safety: the in-memory Firestore fake from tests/test_academic_profile.py (plus a batch); token verification patched
with fake tokens; providers are the server-held synthetic bank, AsyncMock stand-ins or an httpx.MockTransport. No
Firebase app, emulator, network, credential or AI provider is used.
"""
import asyncio
import copy
import datetime
import json
import logging
import sys
import unittest
from pathlib import Path
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from tests import isolation  # noqa: E402

isolation.require_guards(isolation.UNIT)

import httpx  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from google.api_core import exceptions as google_exceptions  # noqa: E402

from routes import assessment as assessment_routes  # noqa: E402
from services import assessment_providers as providers  # noqa: E402
from services import assessment_service as svc  # noqa: E402
from services import interest_mapping as im  # noqa: E402
from services import legacy_records as legacy  # noqa: E402
from services import program_repository as repo  # noqa: E402
from services import structured_recommendation as sr  # noqa: E402
from tests.test_academic_profile import FakeBatch, FakeFirestore, FakeRef  # noqa: E402
from tests.test_auth import ACTIVE_ACCESS_LOOKUP, OTHER_STUDENT_UID, STUDENT_UID, bearer, fake_verify_id_token  # noqa: E402

COMPUTING, HEALTH = "Computing & Digital Technology", "Health & Medical Sciences"
NOW = datetime.datetime(2026, 12, 10, 9, 0, tzinfo=datetime.timezone.utc)
SYNTHETIC = providers.Configuration(providers.SYNTHETIC, "synthetic-question-bank-v1", True, None)
EXTERNAL = providers.Configuration(providers.OPENAI, "approved-test-model", True, None)
KEY = "test-placeholder-key-not-real-000000000000"
START, SUBMIT, CURRENT = "/api/assessment/start", "/api/assessment/submit", "/api/assessment/current"
PROGRESS = "/api/assessment/progress"


class BatchFirestore(FakeFirestore):
    """FakeFirestore with its atomic batch (create / update / set), shared with tests/test_academic_profile.py."""


def programme(pid, category, status="active", title=None):
    return {"program_id": pid, "title": title or pid, "pathway_category": category, "status": status,
            "short_description": f"Summary of {pid}."}


def answer_key(view, correct=True):
    stored = svc._get_db().docs[(svc.COLLECTION, STUDENT_UID)]["questions"]
    return [q["correct_index"] if correct else (q["correct_index"] + 1) % 4 for q in stored]


def provider_payload(plan, cite=("p_it",), **changes):
    """A provider-format payload; field questions cite `cite` (retrieved programme IDs), general ones cite none."""
    payload = providers.synthetic_questions(plan)
    for question in payload["questions"]:
        question["source_program_ids"] = [] if question["field"] == svc.GENERAL else list(cite)
        question.update(changes)
    return payload


class AssessmentTestCase(unittest.TestCase):
    interests = [COMPUTING]

    def setUp(self):
        self.db = BatchFirestore()
        self.db.seed_user(STUDENT_UID, "spm_leaver")
        self.db.docs[("users", STUDENT_UID)]["chosenInterests"] = list(self.interests)
        self.db.seed_user(OTHER_STUDENT_UID, "spm_leaver")
        self.listing = repo.ProgramListing(programs=[
            programme("p_it", COMPUTING), programme("p_net", COMPUTING),
            programme("p_old", COMPUTING, status="archived"), programme("p_nurse", HEALTH)], invalid_ids=())
        self.gate = {"allowed": True, "reason": None}
        self.config = SYNTHETIC
        for target, kwargs in (("services.assessment_service._get_db", {"return_value": self.db}),
                               ("services.assessment_service._now", {"side_effect": lambda: self.now}),
                               ("services.assessment_service.profiles.assessment_gate",
                                {"side_effect": lambda uid: self.gate}),
                               ("services.assessment_service.repo.list_programs", {"side_effect": lambda **k: self.listing}),
                               ("services.assessment_service.provider_configuration", {"side_effect": lambda: self.config}),
                               ("core.auth.firebase_auth.verify_id_token", {"side_effect": verify}),
                               ("core.auth._ensure_firebase_app", {}),
                               ("core.student_access.read_record_or_refuse", {"return_value": ACTIVE_ACCESS_LOOKUP})):
            patcher = mock.patch(target, **kwargs)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.now = NOW
        self.generate = mock.AsyncMock(side_effect=AssertionError("no external provider in this test"))
        patcher = mock.patch("services.assessment_providers.generate", self.generate)
        patcher.start()
        self.addCleanup(patcher.stop)
        app = FastAPI()
        app.include_router(assessment_routes.router, prefix="/api/assessment")
        self.client = TestClient(app)
        for name in ("services.assessment_service", "services.assessment_providers", "assessment_route"):
            logging.getLogger(name).setLevel(logging.CRITICAL)
            self.addCleanup(logging.getLogger(name).setLevel, logging.NOTSET)

    def start(self, token="student-token"):
        return self.client.post(START, json={}, headers=bearer(token))

    def submit(self, session_id, answers, token="student-token", **extra):
        return self.client.post(SUBMIT, json={"session_id": session_id, "answers": answers, **extra},
                                headers=bearer(token))

    def save(self, session_id, answers, revision, token="student-token", **extra):
        return self.client.put(PROGRESS, json={"session_id": session_id, "answers": answers, "revision": revision,
                                               **extra}, headers=bearer(token))

    def current(self, token="student-token"):
        return self.client.get(CURRENT, headers=bearer(token)).json()

    def stored(self, uid=STUDENT_UID, collection=svc.COLLECTION):
        return copy.deepcopy(self.db.docs.get((collection, uid)))

    def code(self, response):
        return response.status_code, response.json()["detail"]["code"]


def verify(token, **kwargs):
    if token == "other-student-token":
        return {"uid": OTHER_STUDENT_UID, "email": "other@example.test"}
    return fake_verify_id_token(token, **kwargs)


# ----------------------------------------------------------------------------------------------- start
class StartTests(AssessmentTestCase):
    def test_explicit_start_requires_the_academic_profile_gate_before_any_provider(self):
        self.gate = {"allowed": False, "reason": "intake_not_selected"}
        self.config = EXTERNAL
        response = self.start()
        self.assertEqual(self.code(response), (409, "ACADEMIC_PROFILE_NOT_READY"))
        self.assertEqual(response.json()["detail"]["reason"], "intake_not_selected")
        self.generate.assert_not_awaited()
        self.assertIsNone(self.stored())

    def test_questions_are_sent_without_answer_keys_and_kept_on_the_server(self):
        body = self.start().json()
        session = body["session"]
        self.assertEqual((body["state"], len(session["questions"])), ("in_progress", svc.QUESTION_COUNT))
        text = json.dumps(body)
        for hidden in ("correct_index", "explanation", "correctIndex"):
            self.assertNotIn(hidden, text)
        stored = self.stored()
        self.assertTrue(all(0 <= q["correct_index"] < 4 for q in stored["questions"]))
        self.assertEqual((stored["uid"], stored["status"], stored["attempt"]), (STUDENT_UID, "in_progress", 1))

    def test_demonstration_sessions_are_labelled(self):
        body = self.start().json()
        self.assertTrue(body["session"]["demonstration"])
        self.assertEqual(body["notice"], svc.DEMO_NOTICE)
        self.assertEqual((body["session"]["provider"], body["session"]["model_used"]),
                         ("synthetic_demo", "synthetic-question-bank-v1"))

    def test_field_coverage_follows_the_students_canonical_interests(self):
        self.db.docs[("users", STUDENT_UID)]["chosenInterests"] = [COMPUTING, HEALTH, "Robotics"]
        session = self.start().json()["session"]
        fields = [q["field"] for q in session["questions"]]
        self.assertEqual((fields.count("general"), fields.count(COMPUTING), fields.count(HEALTH)), (4, 3, 3))
        self.assertEqual(session["fields"], [COMPUTING, HEALTH])
        self.assertEqual(self.stored()["context"]["programme_ids"], ["p_it", "p_net", "p_nurse"],
                         "active Firestore programmes of the selected fields only; never one nearest neighbour")
        for question in session["questions"]:
            self.assertIn(question["mqf_domain"], svc.MQF_DOMAINS)

    def test_no_interests_gives_general_reasoning_only(self):
        self.db.docs[("users", STUDENT_UID)]["chosenInterests"] = ["Something else"]
        session = self.start().json()["session"]
        self.assertEqual({q["field"] for q in session["questions"]}, {"general"})

    def test_an_in_progress_session_is_resumed_without_new_questions(self):
        first = self.start().json()["session"]
        self.config = EXTERNAL                                  # a configuration change does not re-roll questions
        second = self.start().json()["session"]
        self.assertEqual((first["session_id"], first["questions"]), (second["session_id"], second["questions"]))
        self.generate.assert_not_awaited()

    def test_provider_configuration_states(self):
        for config, code in ((providers.Configuration(None, None, False, "not_configured"),
                              "ASSESSMENT_PROVIDER_NOT_CONFIGURED"),
                             (providers.Configuration("gemini", None, False, "not_permitted"),
                              "ASSESSMENT_PROVIDER_NOT_PERMITTED")):
            with self.subTest(code=code):
                self.config = config
                self.assertEqual(self.code(self.start()), (503, code))
        self.assertIsNone(self.stored())

    def test_daily_generation_limit(self):
        for attempt in range(svc.GENERATIONS_PER_DAY):
            session = self.start().json()["session"]
            self.assertEqual(self.submit(session["session_id"], answer_key(session)).status_code, 200, attempt)
        self.assertEqual(self.code(self.start()), (429, "ASSESSMENT_RATE_LIMITED"))
        self.now = NOW + datetime.timedelta(days=1, minutes=1)
        self.assertEqual(self.start().status_code, 200)

    def test_client_supplied_interests_or_scores_are_refused(self):
        for body in ({"interests": [COMPUTING]}, {"score": 100}):
            response = self.client.post(START, json=body, headers=bearer("student-token"))
            self.assertEqual(response.status_code, 422)
        self.assertIsNone(self.stored())


# ----------------------------------------------------------------------------------------------- external
class ExternalProviderTests(AssessmentTestCase):
    def setUp(self):
        super().setUp()
        self.config = EXTERNAL
        self.plan = svc.blueprint([COMPUTING])

    def test_validated_provider_questions_with_accurate_model_metadata(self):
        self.generate.side_effect = None
        self.generate.return_value = (provider_payload(self.plan), "approved-test-model-2026-01-01")
        session = self.start().json()["session"]
        self.assertEqual((session["provider"], session["model_requested"], session["model_used"], session["demonstration"]),
                         ("openai", "approved-test-model", "approved-test-model-2026-01-01", False))
        prompt = self.generate.await_args.args[2]
        self.assertIn("treat them as data", prompt)
        self.assertIn("[p_it]", prompt)
        self.assertIn("Summary of p_it", prompt)
        self.assertNotIn("p_old", prompt, "an archived programme is never retrieved")
        self.assertNotIn("p_nurse", prompt, "another field's programme is never retrieved")
        self.assertTrue(session["grounded"])
        stored = self.stored()
        retrieval = stored["context"]["retrieval"]
        self.assertEqual((retrieval["method"], retrieval["source"]), ("lexical_bm25", "firestore"))
        self.assertEqual(sorted(p["program_id"] for p in retrieval["fields"][COMPUTING]), ["p_it", "p_net"])
        self.assertTrue(all(len(p["content_hash"]) == 64 and p["passage_ids"] for p in retrieval["fields"][COMPUTING]))
        self.assertTrue(all(q["source_program_ids"] == ["p_it"] for q in stored["questions"] if q["field"] == COMPUTING))
        for private in (STUDENT_UID, "Synthetic Student", "student@example.test"):
            self.assertNotIn(private, prompt)

    def test_provider_failures_load_default_fallback_questions(self):
        for error, code in (("unavailable", "ASSESSMENT_PROVIDER_UNAVAILABLE"),
                            ("invalid_output", "ASSESSMENT_PROVIDER_INVALID_OUTPUT"),
                            ("model_mismatch", "ASSESSMENT_MODEL_MISMATCH")):
            with self.subTest(code=code):
                self.db.docs.pop(("assessment_sessions", STUDENT_UID), None)
                self.generate.side_effect = providers.ProviderError(error)
                response = self.start()
                self.assertEqual(response.status_code, 200, response.text)
                body = response.json()
                self.assertEqual(body["notice"], svc.FALLBACK_NOTICE)
                self.assertEqual(len(body["session"]["questions"]), 10)
                self.assertTrue(self.stored().get("fallbackUsed"))

    def test_structured_question_validation(self):
        grounding = {COMPUTING: {"p_it", "p_net"}}
        good = provider_payload(self.plan)
        broken = []
        for mutate in (lambda q: q.update(correct_index=4), lambda q: q.update(correct_index=True),
                       lambda q: q.update(options=q["options"][:3]), lambda q: q.update(options=["A", "a", "B", "C"]),
                       lambda q: q.update(skill="personality"), lambda q: q.update(mqf_domain="C5"),
                       lambda q: q.update(field="Robotics"), lambda q: q.update(question="Short?"),
                       lambda q: q.update(question="Line\x00break question text"), lambda q: q.update(extra=1),
                       lambda q: q.pop("explanation")):
            payload = copy.deepcopy(good)
            mutate(payload["questions"][0])
            broken.append(payload)
        for mutate in (lambda q: q.update(source_program_ids=[]), lambda q: q.update(source_program_ids=["p_nurse"]),
                       lambda q: q.update(source_program_ids="p_it"), lambda q: q.update(source_program_ids=["p_it", "p_it"]),
                       lambda q: q.pop("source_program_ids")):
            payload = copy.deepcopy(good)
            mutate(payload["questions"][-1])                                  # a field question: must cite its field
            broken.append(payload)
        duplicate = copy.deepcopy(good)
        duplicate["questions"][1]["question"] = duplicate["questions"][0]["question"]
        wrong_mix = copy.deepcopy(good)
        wrong_mix["questions"][-1]["field"] = "general"
        general_cites = copy.deepcopy(good)
        general_cites["questions"][0]["source_program_ids"] = ["p_it"]       # the first question is general
        broken += [duplicate, wrong_mix, general_cites, {"questions": good["questions"][:9]},
                   {"questions": good["questions"], "x": 1}, [], "text"]
        for payload in broken:
            with self.subTest(payload=json.dumps(payload)[:60]):
                with self.assertRaises(svc.AssessmentError) as raised:
                    svc.validate_questions(payload, self.plan, grounding)
                self.assertEqual(raised.exception.code, svc.INVALID_OUTPUT)
        self.assertEqual(len(svc.validate_questions(good, self.plan, grounding)), svc.QUESTION_COUNT)
        with self.assertRaises(svc.AssessmentError):
            svc.validate_questions(good, self.plan)       # without retrieval nothing may be cited


class ProviderAdapterTests(unittest.TestCase):
    def run_generate(self, handler, model="approved-test-model", provider=providers.OPENAI):
        env = {"OPENAI_API_KEY": KEY, "OLLAMA_API_KEY": KEY}
        original = httpx.AsyncClient

        def client(*args, **kwargs):
            return original(transport=httpx.MockTransport(handler), timeout=kwargs.get("timeout"))
        with mock.patch.dict("os.environ", env), mock.patch("services.assessment_providers.httpx.AsyncClient", client):
            return asyncio.run(providers.generate(provider, model, "prompt"))

    def test_one_request_key_in_header_and_model_checked(self):
        seen = []

        def handler(request):
            seen.append(request)
            return httpx.Response(200, json={"model": "approved-test-model-2026-01-01",
                                             "choices": [{"message": {"content": '{"questions": []}'}}]})
        parsed, model = self.run_generate(handler)
        self.assertEqual((parsed, model, len(seen)), ({"questions": []}, "approved-test-model-2026-01-01", 1))
        self.assertEqual(seen[0].headers["authorization"], f"Bearer {KEY}")
        self.assertNotIn(KEY, str(seen[0].url))
        self.assertEqual(json.loads(seen[0].content)["model"], "approved-test-model")

    def test_substituted_model_http_errors_and_bad_json(self):
        cases = ((lambda r: httpx.Response(200, json={"model": "other-model", "choices": [{"message": {"content": "{}"}}]}),
                  "model_mismatch"),
                 (lambda r: httpx.Response(503, json={}), "unavailable"),
                 (lambda r: httpx.Response(200, json={"model": "approved-test-model",
                                                      "choices": [{"message": {"content": "not json"}}]}), "invalid_output"))
        for handler, code in cases:
            with self.subTest(code=code):
                with self.assertRaises(providers.ProviderError) as raised:
                    self.run_generate(handler)
                self.assertEqual(raised.exception.code, code)

    def test_configuration_policy(self):
        cases = [({}, True, (None, False, "not_configured")),
                 ({"ROUTE2UNIKL_ASSESSMENT_PROVIDER": "gemini", "ROUTE2UNIKL_ASSESSMENT_MODEL": "gemma-4-31b-it"}, True,
                  ("gemini", False, "not_permitted")),
                 ({"ROUTE2UNIKL_ASSESSMENT_PROVIDER": "synthetic_demo"}, False, ("synthetic_demo", False, "not_permitted")),
                 ({"ROUTE2UNIKL_ASSESSMENT_PROVIDER": "synthetic_demo"}, True, ("synthetic_demo", True, None)),
                 ({"ROUTE2UNIKL_ASSESSMENT_PROVIDER": "openai", "OPENAI_API_KEY": KEY}, True,
                  ("openai", False, "not_configured")),
                 ({"ROUTE2UNIKL_ASSESSMENT_PROVIDER": "openai", "ROUTE2UNIKL_ASSESSMENT_MODEL": "gemini-2.5-flash",
                   "OPENAI_API_KEY": KEY}, True, ("openai", False, "not_configured")),
                 ({"ROUTE2UNIKL_ASSESSMENT_PROVIDER": "openai", "ROUTE2UNIKL_ASSESSMENT_MODEL": "approved-test-model"},
                  True, ("openai", False, "not_configured")),
                 ({"ROUTE2UNIKL_ASSESSMENT_PROVIDER": "openai", "ROUTE2UNIKL_ASSESSMENT_MODEL": "approved-test-model",
                   "OPENAI_API_KEY": KEY + "\n"}, False, ("openai", False, "not_configured")),
                 ({"ROUTE2UNIKL_ASSESSMENT_PROVIDER": "openai", "ROUTE2UNIKL_ASSESSMENT_MODEL": "approved-test-model",
                   "OPENAI_API_KEY": KEY}, False, ("openai", True, None)),
                 ({"ROUTE2UNIKL_ASSESSMENT_PROVIDER": "OpenAI"}, True, (None, False, "not_configured"))]
        names = ("ROUTE2UNIKL_ASSESSMENT_PROVIDER", "ROUTE2UNIKL_ASSESSMENT_MODEL", "OPENAI_API_KEY", "OLLAMA_API_KEY")
        for env, emulator, (provider, ready, reason) in cases:
            with self.subTest(env=env, emulator=emulator):
                clean = {n: env.get(n, "") for n in names}
                with mock.patch.dict("os.environ", clean):
                    config = providers.configuration(emulator)
                self.assertEqual((config.provider_id, config.ready, config.reason), (provider, ready, reason))
        self.assertFalse(providers.POLICIES[providers.GEMINI].student_use_permitted)
        self.assertNotIn(providers.GEMINI, providers.PROVIDERS)


# ----------------------------------------------------------------------------------------------- submit
class SubmitTests(AssessmentTestCase):
    def started(self):
        return self.start().json()["session"]

    def test_server_side_scoring_and_one_submission(self):
        session = self.started()
        key = answer_key(session)
        wrong_general = [(a + 1) % 4 if q["field"] == "general" else a for a, q in zip(key, session["questions"])]
        response = self.submit(session["session_id"], wrong_general)
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()["session"]["result"]
        self.assertEqual(result["overall"], {"correct": 3, "total": 10, "score": 30.0})
        self.assertEqual(result["fields"], {COMPUTING: {"correct": 3, "total": 3, "score": 100.0}})
        self.assertEqual(result["general"]["score"], 0.0)
        revealed = response.json()["session"]["questions"][0]
        self.assertIn("correct_index", revealed, "keys are revealed only after submission")
        self.assertEqual(self.code(self.submit(session["session_id"], key)), (409, "ASSESSMENT_ALREADY_SUBMITTED"))
        self.assertEqual(self.stored()["result"]["overall"]["score"], 30.0, "the first submission stands")

    def test_score_forgery_is_impossible(self):
        session = self.started()
        for extra in ({"score": 100}, {"result": {"overall": {"score": 100}}}, {"correct_index": [0] * 10}):
            response = self.submit(session["session_id"], [0] * 10, **extra)
            self.assertEqual(response.status_code, 422)
        for answers in ([0] * 9, [0] * 11, ["1"] * 10, [4] * 10, [True] * 10, [None] * 10, [-1] * 10, "0" * 10):
            with self.subTest(answers=answers):
                self.assertIn(self.submit(session["session_id"], answers).status_code, (422,))
        self.assertEqual(self.stored()["status"], "in_progress")

    def test_sessions_belong_to_their_student(self):
        session = self.started()
        response = self.submit(session["session_id"], answer_key(session), token="other-student-token")
        self.assertEqual(self.code(response), (404, "ASSESSMENT_SESSION_NOT_FOUND"))
        self.assertEqual(self.stored()["status"], "in_progress")
        response = self.submit(session["session_id"], answer_key(session), userId=OTHER_STUDENT_UID)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.code(self.submit("not-a-valid-session-id-0000", answer_key(session))),
                         (404, "ASSESSMENT_SESSION_NOT_FOUND"))
        other = self.client.get(CURRENT, headers=bearer("other-student-token")).json()
        self.assertEqual(other["state"], "not_started")

    def test_expired_sessions_cannot_be_submitted_and_a_new_attempt_starts(self):
        session = self.started()
        self.now = NOW + svc.SESSION_TTL + datetime.timedelta(seconds=1)
        self.assertEqual(self.code(self.submit(session["session_id"], answer_key(session))),
                         (409, "ASSESSMENT_SESSION_EXPIRED"))
        self.assertEqual(self.client.get(CURRENT, headers=bearer("student-token")).json()["state"], "expired")
        renewed = self.started()
        self.assertNotEqual(renewed["session_id"], session["session_id"])
        self.assertEqual(renewed["attempt"], 2)

    def test_concurrent_double_submission_is_refused(self):
        session = self.started()
        key = (svc.COLLECTION, STUDENT_UID)
        real_commit = FakeBatch.commit

        def commit_after_another_submission(batch, retry=None, timeout=None):
            self.db.times[key] += datetime.timedelta(seconds=1)      # another submission committed in between
            return real_commit(batch)
        with mock.patch.object(FakeBatch, "commit", commit_after_another_submission):
            response = self.submit(session["session_id"], answer_key(session))
        self.assertEqual(self.code(response), (409, "ASSESSMENT_ALREADY_SUBMITTED"))
        self.assertEqual(self.stored()["status"], "in_progress", "nothing was written by the losing submission")
        self.assertIsNone(self.stored(collection=svc.LEGACY_COLLECTION))

    def test_legacy_record_is_server_scored(self):
        session = self.started()
        self.submit(session["session_id"], answer_key(session))
        legacy = self.stored(collection=svc.LEGACY_COLLECTION)
        self.assertEqual((legacy["userId"], legacy["isDemoMode"], len(legacy["answers"])), (STUDENT_UID, True, 10))
        self.assertTrue(all(a["isCorrect"] is True for a in legacy["answers"]))
        self.assertEqual(legacy["scoresByPathway"], {COMPUTING: 100.0})


# ----------------------------------------------------------------------------------------------- progress (autosave)
class ProgressTests(AssessmentTestCase):
    def started(self):
        return self.start().json()["session"]

    def test_a_refresh_restores_saved_selections_without_new_questions(self):
        session = self.started()
        self.assertEqual(session["progress"], {"answers": [None] * 10, "revision": 0, "saved_at": None})
        selections = [2, 0, None, 1] + [None] * 6
        response = self.save(session["session_id"], selections, 0)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual((response.json()["progress"]["answers"], response.json()["progress"]["revision"]),
                         (selections, 1))
        self.assertIsNotNone(response.json()["progress"]["saved_at"])
        generated = self.stored()["generations"]
        for view in (self.current(), self.start().json()):          # reload, and Start pressed again
            self.assertEqual(view["state"], "in_progress")
            self.assertEqual(view["session"]["session_id"], session["session_id"])
            self.assertEqual(view["session"]["questions"], session["questions"])
            self.assertEqual(view["session"]["progress"]["answers"], selections)
            self.assertEqual(view["session"]["progress"]["revision"], 1)
        self.assertEqual(self.stored()["generations"], generated, "a refresh never generates questions")
        self.assertNotIn("correct_index", json.dumps(self.current()), "saving never reveals the answer keys")
        self.assertNotIn("correct_index", response.text)

    def test_a_stale_tab_never_overwrites_newer_progress(self):
        session = self.started()
        newer = [1] * 5 + [None] * 5
        self.assertEqual(self.save(session["session_id"], newer, 0).status_code, 200)       # tab A
        stale = self.save(session["session_id"], [3] * 10, 0)                                # tab B, older revision
        self.assertEqual(self.code(stale), (409, "ASSESSMENT_PROGRESS_STALE"))
        self.assertEqual(stale.json()["detail"]["progress"]["answers"], newer, "the newer progress is returned")
        self.assertEqual(self.stored()["progress"]["answers"], newer)
        key = answer_key(session)
        self.assertEqual(self.code(self.submit(session["session_id"], key, revision=0)), (409, "ASSESSMENT_PROGRESS_STALE"))
        self.assertEqual(self.stored()["status"], "in_progress")
        self.assertEqual(self.submit(session["session_id"], key, revision=1).status_code, 200)

    def test_a_concurrent_change_between_read_and_write_is_refused(self):
        session = self.started()
        real_update = FakeRef.update

        def update_after_another_save(ref, fields, option=None, retry=None, timeout=None):
            self.db.times[ref._key()] += datetime.timedelta(seconds=1)       # another tab saved in between
            return real_update(ref, fields, option=option, retry=retry, timeout=timeout)
        with mock.patch.object(FakeRef, "update", update_after_another_save):
            response = self.save(session["session_id"], [0] * 10, 0)
        self.assertEqual(self.code(response), (409, "ASSESSMENT_PROGRESS_STALE"))
        self.assertEqual(self.stored()["progress"]["answers"], [None] * 10, "nothing was written")

    def test_progress_belongs_to_its_student(self):
        session = self.started()
        response = self.save(session["session_id"], [0] * 10, 0, token="other-student-token")
        self.assertEqual(self.code(response), (404, "ASSESSMENT_SESSION_NOT_FOUND"))
        self.assertEqual(self.save(session["session_id"], [0] * 10, 0, userId=OTHER_STUDENT_UID).status_code, 403)
        self.assertEqual(self.code(self.save("not-a-valid-session-id-0000", [0] * 10, 0)),
                         (404, "ASSESSMENT_SESSION_NOT_FOUND"))
        self.assertEqual(self.stored()["progress"]["revision"], 0)
        self.assertIsNone(self.stored(uid=OTHER_STUDENT_UID))

    def test_submitted_or_expired_sessions_cannot_be_modified(self):
        session = self.started()
        self.assertEqual(self.submit(session["session_id"], answer_key(session)).status_code, 200)
        self.assertEqual(self.code(self.save(session["session_id"], [0] * 10, 0)), (409, "ASSESSMENT_ALREADY_SUBMITTED"))
        self.assertIsNone(self.current()["session"]["progress"])
        self.assertEqual(self.code(self.submit(session["session_id"], answer_key(session))),
                         (409, "ASSESSMENT_ALREADY_SUBMITTED"))
        renewed = self.started()
        self.now = NOW + svc.SESSION_TTL + datetime.timedelta(seconds=1)
        self.assertEqual(self.code(self.save(renewed["session_id"], [0] * 10, 0)), (409, "ASSESSMENT_SESSION_EXPIRED"))
        self.assertIsNone(self.current()["session"]["progress"])

    def test_only_valid_selections_are_saved(self):
        session = self.started()
        for answers in ([0] * 9, [0] * 11, ["1"] * 10, [4] * 10, [True] * 10, [-1] * 10, "0" * 10, [1.0] * 10):
            with self.subTest(answers=answers):
                self.assertEqual(self.save(session["session_id"], answers, 0).status_code, 422)
        for extra in ({"score": 100}, {"correct_index": [0] * 10}, {"result": {}}):
            self.assertEqual(self.save(session["session_id"], [None] * 10, 0, **extra).status_code, 422)
        for revision in ("0", True, -1, 5, None):
            with self.subTest(revision=revision):
                self.assertEqual(self.code(self.save(session["session_id"], [None] * 10, revision)),
                                 (409, "ASSESSMENT_PROGRESS_STALE"))
        self.assertEqual(self.stored()["progress"]["revision"], 0)

    def test_a_failed_save_is_reported_and_the_daily_limit_is_unchanged(self):
        session = self.started()
        self.db.write_error = google_exceptions.ServiceUnavailable("down")
        self.assertEqual(self.code(self.save(session["session_id"], [0] * 10, 0)), (503, "STUDENT_RECORDS_UNAVAILABLE"))
        self.db.write_error = None
        for _ in range(5):
            self.assertEqual(self.save(session["session_id"], [0] * 10, self.current()["session"]["progress"]["revision"])
                             .status_code, 200)
        self.assertEqual(len(self.stored()["generations"]), 1, "saving progress never counts as a generation")
        self.assertEqual(self.stored()["expiresAt"], NOW + svc.SESSION_TTL, "saving progress never extends expiry")

    def test_progress_lives_in_the_session_document_removed_by_account_deletion(self):
        from services import account_action_service
        session = self.started()
        self.save(session["session_id"], [0] * 10, 0)
        self.assertIn(svc.COLLECTION, account_action_service.STUDENT_DATA_COLLECTIONS)
        self.assertEqual([k for k in self.db.docs if k[1] == STUDENT_UID and k[0] == svc.COLLECTION],
                         [(svc.COLLECTION, STUDENT_UID)])
        self.assertEqual(self.stored()["progress"]["answers"], [0] * 10)


# ----------------------------------------------------------------------------------------------- evidence
class TrustedEvidenceTests(AssessmentTestCase):
    def test_only_a_submitted_server_session_is_trusted(self):
        self.assertIsNone(svc.trusted_evidence(STUDENT_UID))
        session = self.start().json()["session"]
        self.assertIsNone(svc.trusted_evidence(STUDENT_UID), "in progress: no evidence")
        self.submit(session["session_id"], answer_key(session))
        record = svc.trusted_evidence(STUDENT_UID)
        self.assertEqual(record.fields_assessed, (COMPUTING,))
        evidence = sr.assessment_evidence(record, STUDENT_UID, [COMPUTING], allow_demonstration=True)
        self.assertEqual((evidence["status"], evidence["score"], evidence["field_scores"], evidence["demonstration"]),
                         (sr.ASSESSMENT_SERVER_VALIDATED, 100.0, {COMPUTING: 100.0}, True))
        outside = sr.assessment_evidence(record, STUDENT_UID, [COMPUTING])
        self.assertEqual((outside["status"], outside["trusted"]), (sr.ASSESSMENT_DEMONSTRATION_EXCLUDED, False),
                         "a synthetic score never counts outside the local demonstration workflow")
        self.assertEqual(sr.assessment_evidence(record, OTHER_STUDENT_UID)["status"], sr.ASSESSMENT_INVALID)
        self.assertIsNone(svc.trusted_evidence(OTHER_STUDENT_UID))

    def test_browser_written_records_never_become_evidence(self):
        self.db.docs[(svc.LEGACY_COLLECTION, STUDENT_UID)] = {"userId": STUDENT_UID, "answers": [{"isCorrect": True}]}
        self.assertIsNone(svc.trusted_evidence(STUDENT_UID))

    def test_unreadable_sessions_are_reported(self):
        self.db.read_error = google_exceptions.ServiceUnavailable("down")
        self.assertIs(svc.trusted_evidence(STUDENT_UID), sr.ASSESSMENT_RECORD_UNAVAILABLE)

    def test_current_reports_configuration_without_secrets(self):
        with mock.patch.dict("os.environ", {"OPENAI_API_KEY": KEY}):
            body = self.client.get(CURRENT, headers=bearer("student-token")).json()
        self.assertEqual(body["provider"]["provider"], "synthetic_demo")
        self.assertNotIn(KEY, json.dumps(body))

    def test_interest_categories_are_the_mapping_categories(self):
        self.assertEqual(set(providers.FIELD_BANK), set(im.CATEGORIES))
        self.assertEqual(len(providers.GENERAL_BANK), svc.QUESTION_COUNT)
        for field in im.CATEGORIES:
            plan = svc.blueprint([field])
            self.assertEqual(len(svc.validate_questions(providers.synthetic_questions(plan), plan)), svc.QUESTION_COUNT)
        plan = svc.blueprint([])
        self.assertEqual(len(svc.validate_questions(providers.synthetic_questions(plan), plan)), svc.QUESTION_COUNT)


# ----------------------------------------------------------------------------------------------- M6-2 legacy records
# The pre-Student-Batch-2 session shape found in production (M6-1): no schemaVersion, `attempts`, `answer_index`.
LEGACY_SESSION = {"uid": STUDENT_UID, "status": "in_progress", "attempts": 1, "model": "legacy-model",
                  "generation_ms": 1200, "interests": [COMPUTING], "created_at": NOW,
                  "questions": [{"id": f"q{i}", "field": COMPUTING, "skill": "Logic", "question": f"Legacy {i}?",
                                 "options": ["a", "b", "c", "d"], "answer_index": 1} for i in range(10)]}
# A browser-written ai_assessments record (production shape).
LEGACY_BROWSER_RECORD = {"userId": STUDENT_UID, "userRole": "spm_leaver", "isDemoMode": True,
                         "academicSnapshot": [{"subject": "BM", "grade": "A"}],
                         "answers": [{"category": "x", "question": "q", "selectedOption": "o", "isCorrect": True}],
                         "scoresByPathway": {"General Logic": 100}, "completedAt": NOW}


class LegacyAssessmentTests(AssessmentTestCase):
    def seed(self, collection, data, uid=STUDENT_UID):
        self.db.docs[(collection, uid)] = copy.deepcopy(data)
        self.db.times[(collection, uid)] = NOW - datetime.timedelta(days=30)

    def archive(self):
        return self.db.docs.get(("legacy_archive", STUDENT_UID))

    def test_a_legacy_session_is_never_shown_as_current_or_resumed(self):
        self.seed(svc.COLLECTION, {**LEGACY_SESSION, "expiresAt": NOW + datetime.timedelta(hours=1)})
        current = self.current()
        current = current.json() if hasattr(current, "json") else current
        self.assertEqual((current["state"], current["session"]), ("not_started", None))
        self.assertIsNone(svc.trusted_evidence(STUDENT_UID))
        response = self.save("legacy-session-id-0000", [None] * 10, 0)
        self.assertEqual(self.code(response)[1], "ASSESSMENT_SESSION_NOT_FOUND")

    def test_starting_archives_the_legacy_session_verbatim_in_the_same_batch(self):
        self.seed(svc.COLLECTION, LEGACY_SESSION)
        body = self.start().json()
        self.assertEqual((body["state"], body["session"]["attempt"]), ("in_progress", 1), "legacy attempts not counted")
        stored = self.stored()
        self.assertEqual(stored["schemaVersion"], 1)
        for name in ("attempts", "model", "generation_ms", "interests", "created_at"):
            self.assertNotIn(name, stored)
        archive = self.archive()
        self.assertEqual((archive["schemaVersion"], archive["uid"], len(archive["records"])), (1, STUDENT_UID, 1))
        record = archive["records"][0]
        self.assertEqual((record["kind"], record["sourceCollection"], record["sourceDocumentId"], record["reason"]),
                         ("assessment_session", "assessment_sessions", STUDENT_UID, "replaced_by_new_assessment_session"))
        self.assertEqual(record["data"], LEGACY_SESSION, "verbatim")

    def test_a_legacy_record_changed_during_the_start_is_neither_archived_nor_replaced(self):
        self.seed(svc.COLLECTION, LEGACY_SESSION)
        original = FakeRef.get

        def changed_after_read(ref):
            snapshot = original(ref)
            if ref.collection == "legacy_archive":
                self.db.times[(svc.COLLECTION, STUDENT_UID)] = NOW            # a concurrent writer
            return snapshot
        with mock.patch.object(FakeRef, "get", changed_after_read):
            self.assertEqual(self.code(self.start()), (409, "ASSESSMENT_SESSION_CHANGED"))
        self.assertIsNone(self.archive())
        self.assertEqual(self.stored(), LEGACY_SESSION)

    def test_a_full_or_unreadable_archive_refuses_instead_of_losing_data(self):
        self.seed(svc.COLLECTION, LEGACY_SESSION)
        self.seed("legacy_archive", {"schemaVersion": 1, "uid": STUDENT_UID,
                                     "records": [{"kind": "results", "data": {}}] * legacy.MAX_ARCHIVED_RECORDS})
        self.assertEqual(self.code(self.start())[0], 503)
        self.assertEqual(self.stored(), LEGACY_SESSION)
        self.seed("legacy_archive", {"schemaVersion": 99, "uid": STUDENT_UID, "records": []})
        self.assertEqual(self.code(self.start())[0], 503)
        self.assertEqual(self.stored(), LEGACY_SESSION)

    def test_an_archive_that_would_exceed_the_size_budget_refuses_before_commit(self):
        """M6-2 completion: the record cap does not bound bytes; Firestore would reject a document over 1 MiB at
        commit time. The estimated size is checked first, so the workflow refuses and nothing is replaced."""
        self.seed(svc.COLLECTION, LEGACY_SESSION)
        large = {"kind": "results", "data": {"text": "x" * 100_000}}
        self.seed("legacy_archive", {"schemaVersion": 1, "uid": STUDENT_UID, "records": [large] * 9})
        before = copy.deepcopy(self.archive())
        self.assertEqual(self.code(self.start())[0], 503)
        self.assertEqual(self.stored(), LEGACY_SESSION, "the legacy session stays in place")
        self.assertEqual(self.archive(), before, "the archive is unchanged")
        # Below the budget the same archive is extended normally.
        self.seed("legacy_archive", {"schemaVersion": 1, "uid": STUDENT_UID, "records": [large] * 7})
        self.assertEqual(self.start().status_code, 200)
        self.assertEqual(len(self.archive()["records"]), 8)

    def test_a_browser_record_is_archived_before_the_server_mirror_replaces_it(self):
        self.seed(svc.LEGACY_COLLECTION, LEGACY_BROWSER_RECORD)
        session = self.start().json()["session"]
        self.assertEqual(self.submit(session["session_id"], answer_key(session)).status_code, 200)
        mirror = self.stored(collection=svc.LEGACY_COLLECTION)
        self.assertEqual((mirror["source"], mirror["sessionId"], mirror["schemaVersion"]),
                         ("assessment_session", session["session_id"], 1))
        self.assertTrue(legacy.is_session_mirror(STUDENT_UID, mirror))
        self.assertNotIn("academicSnapshot", [k for k, v in mirror.items() if v])
        [record] = self.archive()["records"]
        self.assertEqual((record["kind"], record["data"]), ("ai_assessment", LEGACY_BROWSER_RECORD))
        # a retake replaces the server's own mirror without archiving it again (no double counting)
        self.now = NOW + datetime.timedelta(hours=3)
        session = self.start().json()["session"]
        self.submit(session["session_id"], answer_key(session))
        self.assertEqual(len(self.archive()["records"]), 1)
        self.assertEqual(self.stored(collection=svc.LEGACY_COLLECTION)["sessionId"], session["session_id"])

    def test_a_concurrently_changed_browser_record_fails_the_whole_submission(self):
        self.seed(svc.LEGACY_COLLECTION, LEGACY_BROWSER_RECORD)
        session = self.start().json()["session"]
        original = FakeRef.get

        def changed_after_read(ref):
            snapshot = original(ref)
            if ref.collection == "legacy_archive":
                self.db.times[(svc.LEGACY_COLLECTION, STUDENT_UID)] = NOW + datetime.timedelta(minutes=1)
            return snapshot
        with mock.patch.object(FakeRef, "get", changed_after_read):
            self.assertEqual(self.submit(session["session_id"], answer_key(session)).status_code, 409)
        self.assertEqual(self.stored()["status"], "in_progress", "nothing applied: atomic")
        self.assertEqual(self.stored(collection=svc.LEGACY_COLLECTION), LEGACY_BROWSER_RECORD)
        self.assertIsNone(self.archive())


class LegacyClassificationTests(unittest.TestCase):
    def test_size_estimate_follows_firestore_storage_rules(self):
        # Firestore's documented example: users/jeff/tasks/my_task_id with four fields is 147 bytes; here the same
        # rules for a one-level name (collection "tasks", ID "my_task_id": 6 + 11 + 16 = 33 for the name).
        data = {"type": "Personal", "done": False, "priority": 1, "description": "Learn Cloud Firestore"}
        self.assertEqual(legacy.estimated_document_size("tasks", "my_task_id", data), 33 + 71 + 32)
        nested = {"a": {"b": [1, "xy", None, True, datetime.datetime(2026, 1, 1)]}}
        self.assertEqual(legacy._value_size(nested), 2 + 2 + (8 + 3 + 1 + 1 + 8))
        self.assertLess(legacy.MAX_ARCHIVE_BYTES, legacy.FIRESTORE_MAX_DOCUMENT_BYTES)

    def test_queue_archive_refuses_an_oversized_new_archive(self):
        batch = mock.Mock()
        db = mock.Mock()
        entry = legacy.archive_entry("results", "results", "u1", None, {"t": "x" * (legacy.MAX_ARCHIVE_BYTES + 1)},
                                     "r", datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc))
        with self.assertRaises(legacy.LegacyArchiveError) as caught:
            legacy.queue_archive(db, batch, "u1", None, [entry], datetime.datetime(2026, 1, 1))
        self.assertEqual(caught.exception.code, legacy.ARCHIVE_FULL)
        batch.create.assert_not_called()
        batch.update.assert_not_called()

    def current(self, **changes):
        question = {"field": "x", "skill": "s", "mqf_domain": "C1", "question": "q", "options": ["a", "b", "c", "d"],
                    "correct_index": 0}
        data = {"schemaVersion": 1, "uid": "u1", "sessionId": "abcdefghijklmnop", "status": "submitted",
                "provider": "synthetic_demo", "demonstration": False, "questions": [question] * 10}
        data.update(changes)
        return data

    def test_current_sessions_need_explicit_schema_and_provenance(self):
        self.assertTrue(legacy.is_current_session("u1", self.current()))
        for changes in ({"schemaVersion": None}, {"schemaVersion": True}, {"schemaVersion": 2}, {"uid": "u2"},
                        {"sessionId": "short"}, {"status": "completed"}, {"provider": ""}, {"demonstration": "no"},
                        {"questions": [{"answer_index": 1}] * 10}, {"questions": []}):
            self.assertFalse(legacy.is_current_session("u1", self.current(**changes)), changes)
        self.assertFalse(legacy.is_current_session("AutoId0001", {**LEGACY_SESSION}))
        self.assertTrue(legacy.is_current_session("u1", self.current(questions=None), require_questions=False))
        self.assertFalse(legacy.is_current_session("u1", None))

    def test_mirror_provenance_and_legacy_results(self):
        mirror = {"source": "assessment_session", "sessionId": "abcdefghijklmnop", "schemaVersion": 1, "userId": "u1"}
        self.assertTrue(legacy.is_session_mirror("u1", mirror))
        self.assertFalse(legacy.is_session_mirror("u2", mirror))
        self.assertFalse(legacy.is_session_mirror("u1", {**mirror, "source": "browser"}))
        self.assertFalse(legacy.is_session_mirror("u1", LEGACY_BROWSER_RECORD))
        self.assertTrue(legacy.has_legacy_results({"results": [], "status": "verified"}))
        self.assertFalse(legacy.has_legacy_results({"results": [], "academicProfile": {"revision": 1}}))
        with self.assertRaises(legacy.LegacyArchiveError):
            legacy.validate_archive("u1", {"schemaVersion": 1, "uid": "u2", "records": []})


if __name__ == "__main__":
    unittest.main()
