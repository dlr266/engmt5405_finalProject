"""Evaluation refuses missing labels, duplicate IDs and unsupported precision claims."""
import copy

import pytest

from evals.prepare_review_labels import prepare
from evals.score_reviews import score


def human(value="1"):
    return {"snapshot_id":"2026-09-19","listing_id":"1","review_id":"1234567890123456789",
            "comments":"Dirty sheets.","status":"Complete","sentiment":"negative", "cleanliness":value,
            "complaint_evidence":"cleanliness: Dirty sheets"}


def model(value="1"):
    row=human(value);row["prediction_status"]="classified"
    return row


def test_known_confusion_matrix_and_undefined_zero_support():
    a,b=human(),human("0");b["review_id"]="b"
    x,y=model(),model();y["review_id"]="b"
    result=score([a,b],[x,y],["cleanliness"],["positive","neutral","negative"])
    m=result["metrics"][0]
    assert (m["tp"],m["fp"],m["fn"],m["tn"])==(1,1,0,0)
    assert m["precision"]==.5 and m["recall"]==1 and m["f1"]==pytest.approx(2/3)
    absent=score([human("0")],[model("0")],["cleanliness"],["negative"])["metrics"][0]
    assert absent["f1"] is None and absent["recall"] is None


def test_pending_human_labels_produces_no_accuracy_claim():
    row=human();row["status"]="Not started";row["cleanliness"]=""
    result=score([row],[model()],["cleanliness"],["negative"])
    assert result["status"]=="awaiting_human_labels"
    assert result["metrics"][0]["f1"] is None


def test_blank_completed_label_is_not_zero():
    with pytest.raises(ValueError,match="invalid labels"):
        score([human("")],[model()],["cleanliness"],["negative"])


def test_duplicate_or_missing_prediction_is_rejected():
    with pytest.raises(ValueError,match="Duplicate"):
        score([human(),human()],[model()],["cleanliness"],["negative"])
    with pytest.raises(ValueError,match="Missing or unresolved"):
        score([human()],[],["cleanliness"],["negative"])
    abstention=model();abstention["prediction_status"]="unresolved"
    result=score([human()],[abstention],["cleanliness"],["negative"])
    assert result["model_abstentions"]==1 and result["classification_coverage"]==0
    assert result["metrics"][0]["fn"]==1 and result["metrics"][0]["tn"]==0


def test_sample_is_reproducible_unlabeled_and_balanced(tmp_path):
    first=prepare(tmp_path/"a");second=prepare(tmp_path/"b")
    assert first==second and len(first)==200
    assert len({x["review_id"] for x in first})==200
    for name in {x["assigned_to"] for x in first}:
        assert sum(x["assigned_to"]==name and x["phase"]=="Presentation" for x in first)==17
    assert all(x["status"]=="Not started" and x["sentiment"]=="" for x in first)


def test_ai_drafts_do_not_count_as_completed_human_review():
    row=human();row.update({"AI_label_source":"Claude Haiku 5.5","human_review_status":"Pending"})
    with pytest.raises(ValueError,match="not recorded completed human review"):
        score([row],[model()],["cleanliness"],["negative"])


def test_reviewed_ai_references_are_reported_with_their_provenance():
    row=human();row.update({"AI_label_source":"Claude Haiku 5.5","human_review_status":"Reviewed",
                           "human_reviewer":"Xinrui Xu","reviewed_at":"2026-11-20"})
    result=score([row],[model()],["cleanliness"],["negative"])
    assert result["reference_label_method"]=="AI-assisted, human-reviewed"
    assert result["n_reviewed"]==1 and result["n_pending"]==0
    assert "not independent" in result["interpretation"]


def test_all_ai_draft_rows_keep_human_review_pending(tmp_path):
    from evals.prepare_ai_review_labels import prepare as prepare_ai
    rows,summary=prepare_ai(tmp_path)
    assert len(rows)==200 and summary["ai_drafts"]==199 and summary["needs_discussion"]==1
    assert all(r["human_review_status"]=="Pending" and not r["human_reviewer"] and not r["reviewed_at"] for r in rows)
