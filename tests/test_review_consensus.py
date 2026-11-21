"""Final references require real source alignment and recorded joint decisions."""
import copy
from pathlib import Path

import pytest

from evals.finalize_review_labels import finalize
from evals.score_reviews import read_rows, score
from src.common.config import REPO_ROOT, load_settings


@pytest.fixture
def inputs():
    folder = REPO_ROOT / 'data/labels'
    return [read_rows(folder / name) for name in
            ('review_labels_ai_assisted.csv', 'review_labels_kezia.csv', 'review_consensus.csv')]


def build(inputs):
    config = load_settings()['reviews']
    return finalize(*inputs, config['categories'], config['sentiments'])


def test_consensus_preserves_originals_and_changes_exactly_recorded_judgments(inputs):
    before = copy.deepcopy(inputs)
    rows, manifest = build(inputs)
    assert inputs == before
    assert len(rows) == 200 and manifest['n_double_reviewed'] == 50
    assert manifest['n_included'] == 199 and manifest['n_excluded'] == 1
    assert len(manifest['changed_judgments']) == 6 and manifest['n_changed_reviews'] == 5
    assert manifest['pre_discussion_agreement']['sentiment'] == .94
    assert manifest['pre_discussion_agreement']['complaint_labels'] == .9925
    assert manifest['pre_discussion_agreement']['all_labels'] == .9
    assert rows[16]['sentiment'] == 'neutral' and rows[16]['cleanliness'] == '1'
    assert rows[17]['location and safety'] == '0'
    assert rows[29]['amenities and maintenance'] == '0'
    assert rows[30]['sentiment'] == rows[41]['sentiment'] == 'positive'
    assert all(r['reviewer_count'] == '2' for r in rows[:50])
    assert all(r['reviewer_count'] == '1' for r in rows[50:])


@pytest.mark.parametrize('change', ['missing', 'unconfirmed', 'stale', 'duplicate', 'edited_source', 'bad_quote', 'missing_reviewer'])
def test_incomplete_or_misaligned_consensus_is_rejected(inputs, change):
    if change == 'missing': inputs[2].pop()
    elif change == 'unconfirmed': inputs[2][0]['discussion_status'] = 'Pending joint confirmation'
    elif change == 'stale': inputs[2][0]['Xinrui_original'] = 'positive'
    elif change == 'duplicate': inputs[2].append(copy.deepcopy(inputs[2][0]))
    elif change == 'edited_source': inputs[1][0]['comments'] = 'Edited source'
    elif change == 'bad_quote': inputs[1][16]['complaint_evidence'] = 'cleanliness: fabricated quotation'
    elif change == 'missing_reviewer': inputs[1][49]['human_reviewer'] = ''
    with pytest.raises(ValueError): build(inputs)


def test_recomputed_model_errors_use_consensus_and_preserve_abstentions(inputs):
    rows, _ = build(inputs)
    config = load_settings()['reviews']
    result = score(rows, read_rows(REPO_ROOT / 'evals/reviews/live_run/predictions.csv'),
                   config['categories'], config['sentiments'])
    assert result['n_double_reviewed'] == 50 and result['n_joint_consensus_reviews'] == 5
    assert result['model_abstentions'] == 2
    assert result['sentiment_accuracy'] == pytest.approx(195 / 199)
    metrics = {r['category']: r for r in result['metrics']}
    assert (metrics['cleanliness']['tp'], metrics['cleanliness']['fn']) == (5, 1)
    assert (metrics['amenities and maintenance']['tp'], metrics['amenities and maintenance']['fp'],
            metrics['amenities and maintenance']['fn']) == (20, 1, 1)
    assert (metrics['location and safety']['tp'], metrics['location and safety']['fp']) == (9, 1)
