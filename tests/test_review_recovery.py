"""Replay actual rejected answers and check their recovered evidence through the graph."""
import json

from evals.review_recovery import replay_recorded
from src.agents import reviews
from src.common.config import load_settings
from src.common.contracts import find_result_problems
from src.common.data import load_tables
from src.graph.build_graph import run_listing


def test_recorded_repair_recovers_real_failures_without_accepting_invalid_quotes():
    settings = load_settings()['reviews']
    before, before_citations, _ = replay_recorded({**settings, 'single_review_repair_attempts': 0})
    after, after_citations, _ = replay_recorded({**settings, 'single_review_repair_attempts': 1})
    assert sum(r['prediction_status'] == 'classified' for r in before) == 906
    assert sum(r['prediction_status'] == 'classified' for r in after) == 908
    assert (before_citations, after_citations) == (331, 338)
    remaining = {r['review_id'] for r in after if r['prediction_status'] == 'unresolved'}
    assert '1682800796517284785' in remaining  # still-invalid quote must remain rejected
    assert '1540716395131290065' in remaining  # explicit abstention is preserved


def test_recovered_results_keep_graph_contract_checker_and_plan(monkeypatch):
    monkeypatch.setenv('AIRBNB360_LLM_MODE', 'fake')
    monkeypatch.setenv('AIRBNB360_DATA', 'sample')
    settings = load_settings()['reviews']
    predictions, _, _ = replay_recorded({**settings, 'single_review_repair_attempts': 1})
    tables = load_tables()
    def recorded_result(state):
        listing_id = state['listing_id']
        rows = [r for r in predictions if r['listing_id'] == str(listing_id)]
        selected = reviews.select_reviews(tables['reviews'], listing_id, settings['max_reviews_per_listing'])
        valid = [{'review_id': r['review_id'], 'sentiment': r['sentiment'],
                  'complaints': [{'category': q['category'], 'quote': q['quote']}
                                 for q in json.loads(r['complaint_evidence'])]}
                 for r in rows if r['prediction_status'] == 'classified']
        total = int((tables['reviews']['listing_id'].astype(str) == str(listing_id)).sum())
        return reviews.summarize(listing_id, state['snapshot_id'], selected, valid, [], total, settings)
    monkeypatch.setattr(reviews, 'run', recorded_result)
    for listing_id in tables['demo_listings']['listing_id']:
        result = run_listing(int(listing_id))
        assert not result['errors']
        assert not find_result_problems(result['reviews'])
        assert result['checker']['status'] != 'FAIL'
        assert not result['checker']['held_items']
        assert result['strategy'] is not None
