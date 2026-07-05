"""Value investing score for long-term holdings."""

from typing import Optional


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


def _score_range(val: Optional[float], ideal_lo: float, ideal_hi: float, max_pts: int) -> int:
    if val is None or val <= 0:
        return 0
    if ideal_lo <= val <= ideal_hi:
        return max_pts
    if val < ideal_lo:
        ratio = val / ideal_lo
        return int(max_pts * _clamp(ratio, 0, 1))
    excess = (val - ideal_hi) / ideal_hi
    return int(max_pts * _clamp(1 - excess, 0, 1))


def _score_min(val: Optional[float], threshold: float, max_pts: int) -> int:
    if val is None:
        return 0
    if val >= threshold:
        return max_pts
    return int(max_pts * _clamp(val / threshold, 0, 1))


def _score_max(val: Optional[float], threshold: float, max_pts: int) -> int:
    if val is None or val < 0:
        return max_pts // 2
    if val <= threshold:
        return max_pts
    excess = (val - threshold) / threshold
    return int(max_pts * _clamp(1 - excess * 0.5, 0, 1))


def calculate_score(data: dict) -> int:
    """Score 0-100 combining value, quality, dividends, and growth."""
    score = 0

    # Valuation (35 pts)
    score += _score_range(data.get("pe"), 5, 15, 20)
    score += _score_range(data.get("pb"), 0.5, 2.5, 15)

    # Profitability (25 pts)
    score += _score_min(data.get("roe"), 10, 15)
    score += _score_min(data.get("profit_margin"), 5, 10)

    # Dividends (20 pts)
    score += _score_min(data.get("dividend_yield"), 3, 15)
    if data.get("dividend_yield") and data["dividend_yield"] >= 5:
        score += 5

    # Financial health (10 pts)
    score += _score_max(data.get("debt_to_equity"), 100, 10)

    # Growth (10 pts)
    score += _score_min(data.get("revenue_growth"), 5, 10)

    return min(100, score)


def is_bargain(data: dict, threshold: int = 60) -> bool:
    return calculate_score(data) >= threshold
