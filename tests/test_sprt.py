"""
Tests for SPRT (Sequential Probability Ratio Test) engine.
"""
import pytest
import numpy as np
from app.sprt import run_sprt, ALPHA, BETA, MIN_HISTORY, LOWER, UPPER


def test_sprt_cold_start():
    """Test that SPRT returns 'collecting' state when history is insufficient."""
    history = [0.95, 0.96, 0.97]  # Less than MIN_HISTORY
    current_score = 0.94
    log_sum = 0.0

    state, new_log_sum = run_sprt(history, current_score, log_sum)

    assert state == "collecting"
    assert new_log_sum == 0.0


def test_sprt_no_change_detected():
    """Test that SPRT correctly identifies no change when scores are stable."""
    # Simulate stable similarity scores (high similarity, no change)
    history = [0.95 + np.random.normal(0, 0.01) for _ in range(30)]
    current_score = 0.96  # Similar to baseline
    log_sum = 0.0

    state, new_log_sum = run_sprt(history, current_score, log_sum)

    # After several stable observations, should eventually reach no_change
    for _ in range(10):
        history.append(current_score)
        history.pop(0)
        state, new_log_sum = run_sprt(history, 0.95, new_log_sum)

    assert state in ["no_change", "accumulating"]


def test_sprt_change_detected():
    """Test that SPRT detects change when similarity drops significantly."""
    # Start with stable high similarity
    history = [0.95, 0.96, 0.94, 0.95, 0.96, 0.95, 0.94, 0.95, 0.96, 0.95] + [0.95] * 20

    # Now introduce significantly lower score (indicating change)
    current_score = 0.50  # Much lower than baseline
    log_sum = 0.0

    state, new_log_sum = run_sprt(history, current_score, log_sum)

    # Should start accumulating evidence for change
    assert state in ["accumulating", "change_detected"]
    assert new_log_sum > 0  # Log sum should increase towards UPPER threshold


def test_sprt_accumulating_state():
    """Test that SPRT enters accumulating state with moderate evidence."""
    history = [0.95] * 30
    current_score = 0.85  # Moderately lower
    log_sum = 0.0

    state, new_log_sum = run_sprt(history, current_score, log_sum)

    # Should be accumulating or already decided
    assert state in ["accumulating", "change_detected", "no_change"]


def test_sprt_boundaries():
    """Test that SPRT thresholds are calculated correctly."""
    assert LOWER < 0  # Should be negative
    assert UPPER > 0  # Should be positive
    assert abs(LOWER) < UPPER  # Asymmetric due to alpha/beta values


def test_sprt_with_zero_variance():
    """Test SPRT handles zero variance (all identical scores)."""
    history = [0.95] * 30  # All identical
    current_score = 0.95
    log_sum = 0.0

    # Should not crash, uses fallback sigma = 0.01
    state, new_log_sum = run_sprt(history, current_score, log_sum)

    assert state in ["collecting", "accumulating", "no_change", "change_detected"]


def test_sprt_parameters():
    """Test that SPRT parameters are set correctly."""
    assert ALPHA == 0.05
    assert BETA == 0.20
    assert MIN_HISTORY == 10
