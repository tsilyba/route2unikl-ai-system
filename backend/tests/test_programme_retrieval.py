# backend/tests/test_programme_retrieval.py
"""
Student Batch 3: retrieval for assessment generation (services/programme_retrieval.py) and its integration into the
assessment session (services/assessment_service.py).

Run from the backend directory:
    python -m unittest tests.test_programme_retrieval -v

What these tests establish, stated honestly: RETRIEVAL (relevance, provenance, Firestore as the only content source,
stale and archived data, missing context, the isolated vector adapter on a disposable temporary index with a
deterministic test embedding) and MOCKED GENERATION (the prompt carries the retrieved passages; questions must cite
retrieved programmes; provider failures are reported). They do NOT verify live RAG with a real AI provider: no
provider is called. Safety: unit isolation guards (loopback-only network, no Firebase credential); no embedding
model is loaded or downloaded; backend/chroma_db is never opened.
"""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from tests import isolation  # noqa: E402

isolation.require_guards(isolation.UNIT)

from chromadb.api.types import EmbeddingFunction  # noqa: E402

from services import assessment_service as svc  # noqa: E402
from services import programme_retrieval as retrieval  # noqa: E402
from services import program_repository as repo  # noqa: E402
from tests.test_assessment_service import (COMPUTING, EXTERNAL, HEALTH, AssessmentTestCase,  # noqa: E402
                                           provider_payload)

CREATIVE = "Creative, Arts, Design & Multimedia"


def programme(pid, category, short, knowledge="", status="active", title=None):
    return {"program_id": pid, "title": title or pid.replace("_", " ").title(), "pathway_category": category,
            "status": status, "short_description": short, "knowledge_context": knowledge}


CATALOGUE = [
    programme("p_networks", COMPUTING, "Computer networks, routing and network security for computing technicians.",
              "Students configure networks and study digital technology infrastructure."),
    programme("p_software", COMPUTING, "Software development and programming for the computing industry.",
              "Object-oriented programming, databases and digital systems."),
    programme("p_animation", CREATIVE, "Animation, storyboarding and digital art.", "Character design and motion."),
    programme("p_nursing", HEALTH, "Patient care and clinical practice.", "Anatomy and physiology."),
    programme("p_old", COMPUTING, "Retired computing diploma (archived).", "Old syllabus.", status="archived"),
]


class HashEmbedding(EmbeddingFunction):
    """A deterministic bag-of-words test embedding (no model, no network)."""

    def __init__(self):
        pass

    def __call__(self, input):
        vectors = []
        for text in input:
            vector = [0.0] * 64
            for token in retrieval._tokens(text):
                vector[int(hashlib.md5(token.encode()).hexdigest(), 16) % 64] += 1.0
            norm = sum(v * v for v in vector) ** 0.5 or 1.0
            vectors.append([v / norm for v in vector])
        return vectors

    @staticmethod
    def name():
        return "route2unikl-test-hash"

    def get_config(self):
        return {}

    @staticmethod
    def build_from_config(config):
        return HashEmbedding()


class PassageTests(unittest.TestCase):
    def test_passages_are_traceable_to_the_current_firestore_record(self):
        passages = retrieval.programme_passages(CATALOGUE[0])
        self.assertEqual([p["passage_id"] for p in passages],
                         ["p_networks#short_description:0", "p_networks#knowledge_context:0"])
        self.assertTrue(all(p["content_hash"] == retrieval.content_hash(CATALOGUE[0]) for p in passages))
        edited = dict(CATALOGUE[0], knowledge_context="Edited by an administrator.")
        self.assertNotEqual(retrieval.content_hash(edited), retrieval.content_hash(CATALOGUE[0]))
        long = programme("p_long", COMPUTING, " ".join(["Networks carry data between computers."] * 30))
        chunks = retrieval.programme_passages(long)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(p["text"]) <= retrieval.PASSAGE_CHARS for p in chunks))


class LexicalRetrievalTests(unittest.TestCase):
    def test_relevant_active_programmes_of_the_selected_field_only(self):
        context = retrieval.retrieve([COMPUTING], CATALOGUE)
        items = context["fields"][COMPUTING]
        self.assertEqual({i["program_id"] for i in items}, {"p_networks", "p_software"})
        self.assertNotIn("p_old", json.dumps(context), "archived records are never retrieved")
        self.assertNotIn("p_nursing", json.dumps(context), "another field is never retrieved")
        self.assertEqual((context["method"], context["source"], context["missing_fields"]),
                         ("lexical_bm25", "firestore", []))
        top = items[0]["passages"][0]
        self.assertTrue(set(retrieval._tokens(top["text"])) & set(retrieval._tokens(COMPUTING)),
                        "the most relevant passage shares terms with the field")
        self.assertGreater(top["score"], 0)
        self.assertGreaterEqual(items[0]["relevance"], items[-1]["relevance"])

    def test_ranking_is_relevance_based_and_deterministic(self):
        ranked, _ = retrieval.LexicalRetriever().rank("network security", [
            {"passage_id": "x#a:0", "text": "Cooking and baking."},
            {"passage_id": "y#a:0", "text": "Network security and network routing."},
            {"passage_id": "z#a:0", "text": "Security guards."}])
        self.assertEqual([p["passage_id"] for p, _ in ranked], ["y#a:0", "z#a:0", "x#a:0"])
        self.assertEqual(ranked, retrieval.LexicalRetriever().rank("network security", [p for p, _ in reversed(ranked)])[0])

    def test_a_field_without_active_programmes_is_missing_never_invented(self):
        context = retrieval.retrieve(["Marine & Maritime", COMPUTING], CATALOGUE)
        self.assertEqual(context["missing_fields"], ["Marine & Maritime"])
        self.assertNotIn("Marine & Maritime", context["fields"])
        archived_only = retrieval.retrieve([COMPUTING], [CATALOGUE[4]])
        self.assertEqual((archived_only["fields"], archived_only["missing_fields"]), ({}, [COMPUTING]))

    def test_provenance_records_ids_hashes_and_passages(self):
        provenance = retrieval.provenance(retrieval.retrieve([COMPUTING, CREATIVE], CATALOGUE))
        self.assertEqual(sorted(provenance["fields"]), sorted([COMPUTING, CREATIVE]))
        for items in provenance["fields"].values():
            for item in items:
                self.assertEqual(len(item["content_hash"]), 64)
                self.assertTrue(all(pid.startswith(item["program_id"] + "#") for pid in item["passage_ids"]))
        self.assertNotIn('"text"', json.dumps(provenance), "the session records references, not copies")


class VectorAdapterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "dev-index"

    def test_disposable_index_ranks_current_passages_and_drops_stale_ones(self):
        self.assertEqual(retrieval.build_index(self.path, CATALOGUE, HashEmbedding()), 8, "active records only")
        retriever = retrieval.VectorIndexRetriever(self.path, HashEmbedding())
        context = retrieval.retrieve([COMPUTING], CATALOGUE, retriever)
        self.assertEqual(context["method"], "vector_minilm_chroma")
        self.assertEqual({i["program_id"] for i in context["fields"][COMPUTING]}, {"p_networks", "p_software"})
        self.assertEqual(context["dropped"], [])
        edited = [dict(CATALOGUE[0], short_description="Rewritten after indexing.")] + CATALOGUE[1:]
        context = retrieval.retrieve([COMPUTING], edited, retriever)
        self.assertEqual({d["passage_id"] for d in context["dropped"]},
                         {"p_networks#short_description:0", "p_networks#knowledge_context:0"})
        texts = [p["text"] for i in context["fields"][COMPUTING] for p in i["passages"]]
        self.assertIn("Rewritten after indexing.", texts, "the text always comes from the current Firestore record")
        self.assertNotIn("Computer networks, routing", " ".join(texts), "superseded index text is never used")
        archived = [dict(CATALOGUE[1], status="archived")] + [CATALOGUE[0]]
        context = retrieval.retrieve([COMPUTING], archived, retriever)
        self.assertEqual([i["program_id"] for i in context["fields"][COMPUTING]], ["p_networks"])

    def test_the_protected_index_is_refused_and_never_opened(self):
        with mock.patch("chromadb.PersistentClient", side_effect=AssertionError("opened")):
            for path in (retrieval.PROTECTED_INDEX_DIR, retrieval.PROTECTED_INDEX_DIR / "sub"):
                with self.assertRaises(retrieval.RetrievalUnavailable) as raised:
                    retrieval.VectorIndexRetriever(path, HashEmbedding())
                self.assertEqual(raised.exception.code, "protected_index_refused")
                with self.assertRaises(retrieval.RetrievalUnavailable):
                    retrieval.build_index(path, CATALOGUE, HashEmbedding())

    def test_a_missing_index_or_model_is_reported_never_downloaded(self):
        with self.assertRaises(retrieval.RetrievalUnavailable) as raised:
            retrieval.VectorIndexRetriever(self.path, HashEmbedding())
        self.assertEqual(raised.exception.code, "vector_index_unavailable")
        with mock.patch.object(retrieval, "MODEL_DIR", Path(self.tmp.name) / "no-model"):
            with self.assertRaises(retrieval.RetrievalUnavailable) as raised:
                retrieval.local_embedding_function()
        self.assertEqual(raised.exception.code, "embedding_model_not_available_locally")

    def test_configuration_is_explicit(self):
        with mock.patch.dict("os.environ", {retrieval.RETRIEVER_ENV: ""}):
            self.assertIsInstance(retrieval.configured_retriever(), retrieval.LexicalRetriever)
        for value, code in (("Vector", "retriever_unknown"), ("chroma", "retriever_unknown"),
                            ("vector", "vector_index_path_missing")):
            with mock.patch.dict("os.environ", {retrieval.RETRIEVER_ENV: value, retrieval.INDEX_PATH_ENV: ""}):
                with self.assertRaises(retrieval.RetrievalUnavailable) as raised:
                    retrieval.configured_retriever()
                self.assertEqual(raised.exception.code, code)


class AssessmentGroundingTests(AssessmentTestCase):
    """The assessment session uses retrieval (mocked provider: no live AI)."""
    interests = [COMPUTING, "Marine & Maritime"]

    def setUp(self):
        super().setUp()
        self.listing = repo.ProgramListing(programs=list(CATALOGUE), invalid_ids=())
        self.config = EXTERNAL

    def test_retrieved_passages_ground_the_prompt_and_a_field_without_context_is_not_assessed(self):
        plan = svc.blueprint([COMPUTING])
        self.generate.side_effect = None
        self.generate.return_value = (provider_payload(plan, cite=("p_software",)), "approved-test-model")
        response = self.start()
        self.assertEqual(response.status_code, 200, response.text)
        session = response.json()["session"]
        self.assertEqual((session["fields"], session["missing_fields"], session["grounded"]),
                         ([COMPUTING], ["Marine & Maritime"], True))
        prompt = self.generate.await_args.args[2]
        self.assertIn("[p_software]", prompt)
        self.assertIn("Software development and programming", prompt)
        for absent in ("p_old", "Retired computing", "p_nursing", "Marine"):
            self.assertNotIn(absent, prompt.split("Retrieved passages")[1], absent)
        stored = self.stored()
        self.assertEqual(stored["context"]["selected_fields"], [COMPUTING, "Marine & Maritime"])
        self.assertEqual(stored["blueprint"], [{"field": "general", "count": 7}, {"field": COMPUTING, "count": 3}])
        cited = {q["field"]: q["source_program_ids"] for q in session["questions"]}
        self.assertEqual(cited, {"general": [], COMPUTING: ["p_software"]})

    def test_questions_citing_unretrieved_programmes_are_rejected(self):
        plan = svc.blueprint([COMPUTING])
        self.generate.side_effect = None
        for cite in (("p_nursing",), ("p_old",), ("invented_programme",)):
            with self.subTest(cite=cite):
                self.generate.return_value = (provider_payload(plan, cite=cite), "approved-test-model")
                self.assertEqual(self.code(self.start()), (502, "ASSESSMENT_PROVIDER_INVALID_OUTPUT"))
        self.assertIsNone(self.stored(), "nothing is stored for an ungrounded set")

    def test_unavailable_retrieval_is_reported_before_any_provider_call(self):
        with mock.patch.dict("os.environ", {retrieval.RETRIEVER_ENV: "vector", retrieval.INDEX_PATH_ENV: ""}):
            self.assertEqual(self.code(self.start()), (503, "ASSESSMENT_CONTEXT_UNAVAILABLE"))
        self.generate.assert_not_awaited()
        self.listing_error = True
        with mock.patch("services.assessment_service.repo.list_programs",
                        side_effect=repo.ProgramRepositoryUnavailable()):
            self.assertEqual(self.code(self.start()), (503, "STUDENT_RECORDS_UNAVAILABLE"))
        self.generate.assert_not_awaited()

    def test_provider_failures_are_reported_never_replaced(self):
        from services import assessment_providers as providers
        self.generate.side_effect = providers.ProviderError("unavailable")
        self.assertEqual(self.code(self.start()), (503, "ASSESSMENT_PROVIDER_UNAVAILABLE"))
        self.assertIsNone(self.stored())


if __name__ == "__main__":
    unittest.main()
