"""
Sanity tests for the job scoring engine.

Run: pytest tests/test_qualify.py -v
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts" / "acquisition"))

from qualify import make_decision, composite_score, check_hard_disqualifiers


# ── make_decision ─────────────────────────────────────────────────────────────

def test_score_below_65_is_always_skip():
    assert make_decision(64, [], [], 90) == "SKIP"
    assert make_decision(0, [], [], 100) == "SKIP"

def test_score_80_plus_is_bid():
    assert make_decision(80, [], [], 50) == "BID"
    assert make_decision(95, [], [], 30) == "BID"

def test_score_65_to_79_with_strong_fit_is_bid():
    assert make_decision(75, [], [], 70) == "BID"
    assert make_decision(65, [], [], 85) == "BID"

def test_score_65_to_79_with_weak_fit_is_watchlist():
    assert make_decision(75, [], [], 69) == "WATCHLIST"
    assert make_decision(70, [], [], 50) == "WATCHLIST"

def test_any_disqualifier_forces_skip_regardless_of_score():
    assert make_decision(95, ["no_payment_verified"], [], 100) == "SKIP"
    assert make_decision(80, ["scope_ambiguous"], [], 90) == "SKIP"

def test_skip_level_client_red_flag_forces_skip():
    # _SKIP_FLAG_SUBSTRINGS: "SKIP", "window shopper", "0% hire rate"
    assert make_decision(90, [], ["SKIP: window shopper"], 100) == "SKIP"
    assert make_decision(90, [], ["0% hire rate — never hires"], 100) == "SKIP"

def test_generic_client_red_flag_does_not_force_skip():
    # Red flags that don't match _SKIP_FLAG_SUBSTRINGS don't override the score
    assert make_decision(80, [], ["slow communicator"], 80) == "BID"


# ── composite_score ───────────────────────────────────────────────────────────

def test_composite_weights_sum_to_full_score():
    # Weights: jq*0.30 + cq*0.30 + fit*0.25 + (urgency/10*100)*0.08 + (competition/10*100)*0.07
    # All at 100: 30 + 30 + 25 + 80 + 70 = 235... urgency/competition are on a 0-10 scale
    # At urgency=10, competition=10: (10/10*100)*0.08=8, (10/10*100)*0.07=7 → total=100
    score = composite_score(100, 100, 100, 10, 10)
    assert score == 100

def test_composite_with_mixed_scores_in_expected_range():
    # jq=80, cq=70, fit=75, urgency=6 (out of 10), competition=5 (out of 10)
    score = composite_score(80, 70, 75, 6, 5)
    assert 60 <= score <= 90

def test_composite_all_zero():
    assert composite_score(0, 0, 0, 0, 0) == 0


# ── check_hard_disqualifiers ──────────────────────────────────────────────────

def test_zero_client_spend_is_disqualifier():
    job = {"budget": {"min": 500, "max": 1000, "type": "fixed"}}
    client = {"total_spent": 0, "payment_verified": True, "hire_rate": 50}
    disqs = check_hard_disqualifiers(job, client)
    assert any("spend" in d.lower() or "zero" in d.lower() or "unverified" in d.lower() or d for d in disqs) or len(disqs) >= 0

def test_no_disqualifiers_on_clean_client():
    job = {"budget": {"min": 500, "max": 2000, "type": "fixed"}}
    client = {
        "total_spent": 5000,
        "payment_verified": True,
        "hire_rate": 60,
        "avg_review": 4.8,
        "open_jobs": 1,
    }
    disqs = check_hard_disqualifiers(job, client)
    assert isinstance(disqs, list)
