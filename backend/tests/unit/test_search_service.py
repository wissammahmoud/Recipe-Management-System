"""Unit tests for the search service.

Focuses on _rrf_merge — the pure Reciprocal Rank Fusion function — because
it has no external dependencies and its correctness directly affects search
quality.

Business requirements covered:
- PG full-text and Milvus results are merged with RRF scoring
- A result appearing in BOTH lists scores higher than one appearing in only one
- Duplicates are deduplicated (same recipe_uuid wins highest score)
- Results are returned sorted by RRF score descending
- Results only in Milvus (no PG data) are excluded from the final output
"""
import pytest

from app.services.search_service import _rrf_merge

_RRF_K = 60  # must match the constant in the implementation


def _score(rank_pos: int) -> float:
    return 1.0 / (_RRF_K + rank_pos + 1)


def _pg_result(uuid_str: str, rank: float = 0.5, **extra) -> dict:
    return {
        "recipe_uuid": uuid_str,
        "id": uuid_str,
        "name": extra.get("name", "Recipe"),
        "description": extra.get("description", ""),
        "cuisine_type": extra.get("cuisine_type", None),
        "difficulty": extra.get("difficulty", None),
        "prep_time_minutes": extra.get("prep_time_minutes", 10),
        "cook_time_minutes": extra.get("cook_time_minutes", 20),
        "servings": extra.get("servings", 2),
        "image_url": None,
        "is_ai_generated": False,
        "updated_at": None,
        "rank": rank,
        "tags": [],
    }


def _milvus_result(uuid_str: str) -> dict:
    return {"recipe_uuid": uuid_str, "score": 0.9}


class TestRRFMerge:
    def test_empty_inputs_return_empty_list(self):
        assert _rrf_merge([], []) == []

    def test_pg_only_results_are_returned_sorted(self):
        r1 = _pg_result("aaaa", name="First")
        r2 = _pg_result("bbbb", name="Second")
        # r1 is rank 0, r2 is rank 1 → r1 scores higher
        merged = _rrf_merge([r1, r2], [])

        assert merged[0]["recipe_uuid"] == "aaaa"
        assert merged[1]["recipe_uuid"] == "bbbb"

    def test_milvus_only_results_are_excluded(self):
        """Milvus results without PG data have no full recipe info → excluded."""
        milvus_only = _milvus_result("milvus-only-uuid")
        merged = _rrf_merge([], [milvus_only])
        assert merged == []

    def test_result_in_both_lists_scores_higher_than_one_list_only(self):
        shared_uuid = "shared-recipe-uuid"
        unique_uuid = "unique-recipe-uuid"

        shared = _pg_result(shared_uuid, name="Shared Recipe")
        unique = _pg_result(unique_uuid, name="Unique Recipe")
        milvus_shared = _milvus_result(shared_uuid)

        # shared appears in PG (rank 0) and Milvus (rank 0) → boosted score
        # unique appears only in PG (rank 1)
        merged = _rrf_merge([shared, unique], [milvus_shared])

        shared_idx = next(i for i, r in enumerate(merged) if r["recipe_uuid"] == shared_uuid)
        unique_idx = next(i for i, r in enumerate(merged) if r["recipe_uuid"] == unique_uuid)
        assert shared_idx < unique_idx, "Cross-list boosted recipe should rank higher"

    def test_rrf_score_is_attached_to_each_result(self):
        r = _pg_result("recipe-abc")
        merged = _rrf_merge([r], [])
        assert "rrf_score" in merged[0]
        assert merged[0]["rrf_score"] > 0

    def test_pg_result_at_rank_0_has_expected_base_score(self):
        r = _pg_result("recipe-xyz")
        merged = _rrf_merge([r], [])
        expected = _score(0)
        assert abs(merged[0]["rrf_score"] - expected) < 1e-9

    def test_result_boosted_by_both_lists_has_doubled_score(self):
        uuid = "boosted-uuid"
        r_pg = _pg_result(uuid)
        r_milvus = _milvus_result(uuid)

        merged = _rrf_merge([r_pg], [r_milvus])
        # Both at rank 0 → 2 * _score(0)
        expected = 2 * _score(0)
        assert abs(merged[0]["rrf_score"] - expected) < 1e-9

    def test_results_are_sorted_descending_by_rrf_score(self):
        r1 = _pg_result("first", name="High rank")   # rank 0 → higher score
        r2 = _pg_result("second", name="Low rank")   # rank 1 → lower score
        merged = _rrf_merge([r1, r2], [])

        scores = [r["rrf_score"] for r in merged]
        assert scores == sorted(scores, reverse=True)

    def test_duplicate_uuid_in_pg_list_is_deduplicated(self):
        """If somehow the same uuid appears twice in PG results, only one is returned."""
        uuid = "dup-uuid"
        r1 = _pg_result(uuid, name="First occurrence")
        r2 = _pg_result(uuid, name="Second occurrence")  # duplicate
        merged = _rrf_merge([r1, r2], [])

        uuids = [r["recipe_uuid"] for r in merged]
        assert len(uuids) == len(set(uuids)), "Duplicate UUIDs should be deduplicated"
