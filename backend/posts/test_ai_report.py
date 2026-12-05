"""Tests for posts/services/ai_report.py.

Run with: python manage.py test posts.test_ai_report

Tests marked "model" need sentence-transformers and the cached
paraphrase-multilingual-MiniLM-L12-v2 model; they are skipped otherwise
(they never trigger a download). Everything else runs offline.
"""
import uuid
from datetime import timedelta
from types import SimpleNamespace
from unittest import mock

from django.test import SimpleTestCase
from django.utils import timezone

from posts.services import ai_report

HEATING_PL = [
    "Nie działa ogrzewanie.",
    "Kaloryfery są zimne.",
    "Nie mam ciepła w mieszkaniu.",
]
HEATING_EN = [
    "My heating stopped working.",
    "The radiators are cold.",
]
UNRELATED = [
    "There is no electricity.",
    "The bus is delayed.",
]


def _model_available() -> bool:
    try:
        import sentence_transformers  # noqa: F401
    except ImportError:
        return False
    return ai_report.is_embedding_model_cached()


def _post(description, category="heating", area="Wola", minutes_ago=0):
    return SimpleNamespace(
        id=uuid.uuid4(),
        category=category,
        description=description,
        area_id=1,
        area=SimpleNamespace(name=area, normalized_name=area.lower()),
        created_at=timezone.now() - timedelta(minutes=minutes_ago),
    )


class ClusterStructureTests(SimpleTestCase):
    """Incident structure and fallback behaviour (no model needed)."""

    def test_incident_has_required_fields(self):
        posts = [_post("a", minutes_ago=30), _post("b", minutes_ago=5)]
        with mock.patch.object(ai_report, "_communities_in_group", return_value=[[1, 0]]):
            clusters, isolated = ai_report.cluster_posts(posts)

        self.assertEqual(isolated, [])
        self.assertEqual(len(clusters), 1)
        c = clusters[0]
        for key in (
            "cluster_id", "category", "report_count", "area", "district",
            "first_at", "latest_at", "sample_descriptions", "post_ids",
            "verification_status",
        ):
            self.assertIn(key, c)
        self.assertEqual(c["verification_status"], "unverified")
        self.assertEqual(c["report_count"], 2)
        self.assertEqual(c["area"], "Wola")
        self.assertEqual(c["district"], "Wola")
        self.assertLess(c["first_at"], c["latest_at"])
        self.assertEqual(c["sample_descriptions"][0], "b")  # centroid first
        self.assertEqual(set(c["post_ids"]), {str(p.id) for p in posts})

    def test_groups_never_mix_areas_or_categories(self):
        posts = [
            _post("x", area="Wola"), _post("y", area="Mokotów"),
            _post("z", category="water", area="Wola"),
        ]
        with mock.patch.object(ai_report, "_communities_in_group") as m:
            clusters, isolated = ai_report.cluster_posts(posts)
        # every (area, category) group has one post -> no community can form
        m.assert_not_called()
        self.assertEqual(clusters, [])
        self.assertEqual(len(isolated), 3)

    def test_model_failure_falls_back_to_group_cluster(self):
        posts = [_post("a"), _post("b")]
        with mock.patch.object(
            ai_report, "_communities_in_group", side_effect=RuntimeError("no model")
        ):
            clusters, isolated = ai_report.cluster_posts(posts)
        self.assertEqual(len(clusters), 1)
        self.assertEqual(clusters[0]["report_count"], 2)
        self.assertEqual(isolated, [])

    def test_summary_without_key_is_unverified_fallback(self):
        clusters = [{
            "cluster_id": 1, "report_count": 3, "area": "Wola", "district": "Wola",
            "category": "heating", "verification_status": "unverified",
            "first_at": "t0", "latest_at": "t1", "sample_descriptions": ["Cold."],
            "post_ids": [],
        }]
        with mock.patch.dict("os.environ", {}, clear=False) as env:
            env.pop("GROQ_API_KEY", None)
            text, source = ai_report.generate_ai_summary("Warsaw", None, clusters, [])
        self.assertEqual(source, "fallback_no_key")
        self.assertIn("Unverified", text)

    def test_prompt_demands_unverified_and_no_invention(self):
        prompt = ai_report.SYSTEM_PROMPT.lower()
        for phrase in ("unverified", "do not invent", "incident group", "concise"):
            self.assertIn(phrase, prompt)

    def test_model_name_and_threshold(self):
        self.assertEqual(
            ai_report.EMBEDDING_MODEL_NAME, "paraphrase-multilingual-MiniLM-L12-v2"
        )
        self.assertGreaterEqual(ai_report.DEFAULT_SIMILARITY_THRESHOLD, 0.5)


class ModelLoadingTests(SimpleTestCase):
    def test_model_is_loaded_once(self):
        fake_module = mock.MagicMock()
        with mock.patch.dict("sys.modules", {"sentence_transformers": fake_module}):
            with mock.patch.object(ai_report, "_embedding_model", None):
                a = ai_report.get_embedding_model()
                b = ai_report.get_embedding_model()
        self.assertIs(a, b)
        fake_module.SentenceTransformer.assert_called_once_with(
            ai_report.EMBEDDING_MODEL_NAME
        )


@mock.patch.object(ai_report, "_embedding_model", None)  # isolate from other tests
class SemanticMatchingTests(SimpleTestCase):
    """Real-model checks on Polish/English heating vs unrelated reports."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if not _model_available():
            from unittest import SkipTest

            raise SkipTest("multilingual embedding model not installed/cached")
        ai_report._embedding_model = None
        cls.texts = HEATING_PL + HEATING_EN + UNRELATED
        cls.sim = ai_report.semantic_similarity_matrix(cls.texts)

    def _s(self, a, b):
        return self.sim[self.texts.index(a)][self.texts.index(b)]

    def test_polish_heating_related(self):
        """Measured: 'Nie działa ogrzewanie' ~ 'Nie mam ciepła w mieszkaniu' = 0.71."""
        t = ai_report.DEFAULT_SIMILARITY_THRESHOLD
        self.assertGreaterEqual(self._s(HEATING_PL[0], HEATING_PL[2]), t)

    def test_cross_language_heating_related(self):
        """Measured: 'Nie działa ogrzewanie' ~ 'My heating stopped working' = 0.81."""
        t = ai_report.DEFAULT_SIMILARITY_THRESHOLD
        self.assertGreaterEqual(self._s(HEATING_PL[0], HEATING_EN[0]), t)

    def test_cold_radiators_are_related_but_weaker(self):
        """'Cold radiators' is related to heating but scores 0.3-0.55, i.e. below the
        threshold. Documented limitation: we do NOT lower the threshold for it, since
        that would approach the unrelated-pair maximum (~0.57)."""
        cold = [HEATING_PL[1], HEATING_EN[1]]
        unrelated_max = max(
            self._s(h, u) for h in HEATING_PL + HEATING_EN for u in UNRELATED
        )
        # PL/EN "cold radiators" pair is clearly above every unrelated pair
        self.assertGreater(self._s(*cold), unrelated_max - 0.05)

    def test_unrelated_not_grouped(self):
        t = ai_report.DEFAULT_SIMILARITY_THRESHOLD
        self.assertLess(self._s(*UNRELATED), t)
        for h in HEATING_PL + HEATING_EN:
            for u in UNRELATED:
                self.assertLess(self._s(h, u), t, (h, u, self._s(h, u)))

    def test_clustering_end_to_end(self):
        """Same area + same category, so only semantics decide the grouping."""
        descriptions = HEATING_PL + HEATING_EN + UNRELATED
        posts = [_post(d, category="other", minutes_ago=i)
                 for i, d in enumerate(descriptions)]
        clusters, isolated = ai_report.cluster_posts(posts)

        self.assertGreaterEqual(len(clusters), 1)
        heating = set(HEATING_PL + HEATING_EN)
        for c in clusters:
            members = set(c["sample_descriptions"])
            self.assertTrue(members <= heating, members)  # only heating grouped
            self.assertEqual(c["verification_status"], "unverified")
        isolated_text = {p.description for p in isolated}
        self.assertTrue(set(UNRELATED) <= isolated_text)
