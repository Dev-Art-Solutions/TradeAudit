"""
Unit tests for PerformanceAnalyzer service.
"""

from datetime import datetime, timedelta
import pytest

from tradeaudit.domain.models import Trade
from tradeaudit.domain.analytics import ProfitabilityVerdict
from tradeaudit.app.services.performance_analyzer import PerformanceAnalyzer


def create_sample_trade(
    profit: float,
    realized_r: float = None,
    status: str = "CLOSED",
    close_minutes_offset: int = 0
) -> Trade:
    """Helper function to build a mock trade for performance testing."""
    base_time = datetime(2026, 1, 1, 10, 0)
    open_t = base_time + timedelta(minutes=close_minutes_offset)
    close_t = open_t + timedelta(minutes=30)
    return Trade(
        status=status,
        profit=profit,
        swap=0.0,
        commission=0.0,
        fee=0.0,
        realized_r=realized_r,
        open_time=open_t,
        close_time=close_t
    )


def test_empty_trades_list():
    """Verify behavior when no trades are passed."""
    metrics = PerformanceAnalyzer.analyze([])
    assert metrics.total_trades == 0
    assert metrics.verdict == ProfitabilityVerdict.INSUFFICIENT_DATA
    assert metrics.max_drawdown_r == 0.0
    assert metrics.max_drawdown_monetary == 0.0
    assert metrics.cumulative_r_series == []
    assert metrics.cumulative_monetary_series == []


def test_filters_open_trades():
    """Verify open trades are ignored in performance metrics."""
    open_trade = Trade(status="OPEN", profit=500.0, realized_r=5.0)
    closed_trade = create_sample_trade(profit=100.0, realized_r=2.0, status="CLOSED")

    metrics = PerformanceAnalyzer.analyze([open_trade, closed_trade], min_sample_size=30)
    assert metrics.total_trades == 1
    assert metrics.net_profit == 100.0
    assert metrics.net_r == 2.0


def test_core_metrics_calculation():
    """Verify win rate, profit factor, monetary and R averages, and expectancy."""
    trades = [
        create_sample_trade(profit=100.0, realized_r=2.0, close_minutes_offset=1),
        create_sample_trade(profit=-50.0, realized_r=-1.0, close_minutes_offset=2),
        create_sample_trade(profit=150.0, realized_r=3.0, close_minutes_offset=3),
        create_sample_trade(profit=-50.0, realized_r=-1.0, close_minutes_offset=4),
        create_sample_trade(profit=0.0, realized_r=0.0, close_minutes_offset=5),
    ]

    metrics = PerformanceAnalyzer.analyze(trades, min_sample_size=5)

    assert metrics.total_trades == 5
    assert metrics.winning_trades == 2
    assert metrics.losing_trades == 2
    assert metrics.breakeven_trades == 1

    assert metrics.win_rate == 0.4
    assert metrics.loss_rate == 0.4

    assert metrics.net_profit == 150.0
    assert metrics.gross_profit == 250.0
    assert metrics.gross_loss == 100.0
    assert metrics.profit_factor == 2.5

    assert metrics.avg_win_monetary == 125.0
    assert metrics.avg_loss_monetary == 50.0
    assert metrics.payoff_ratio == 2.5
    assert metrics.breakeven_win_rate == 0.2857
    assert metrics.win_rate_cushion_pct == 11.4
    assert metrics.expectancy_monetary == 30.0

    assert metrics.trades_with_r == 5
    assert metrics.net_r == 3.0
    assert metrics.avg_win_r == 2.5
    assert metrics.avg_loss_r == 1.0
    assert metrics.expectancy_r == 0.6
    assert metrics.payoff_ratio == 2.5
    assert metrics.breakeven_win_rate == 0.2857
    assert metrics.gain_to_pain_ratio == 1.5
    assert metrics.best_trade_r == 3.0
    assert metrics.worst_trade_r == -1.0
    assert metrics.stdev_r is not None and metrics.stdev_r > 0.0


def test_drawdown_curve_r_and_monetary():
    """Verify peak-to-trough max drawdown calculation for R and monetary series."""
    trades = [
        create_sample_trade(profit=100.0, realized_r=2.0, close_minutes_offset=1),   # cum: 100, 2.0R (peak: 100, 2.0R)
        create_sample_trade(profit=-150.0, realized_r=-3.0, close_minutes_offset=2), # cum: -50, -1.0R (dd: 150, 3.0R)
        create_sample_trade(profit=50.0, realized_r=1.0, close_minutes_offset=3),    # cum: 0, 0.0R (dd: 100, 2.0R)
        create_sample_trade(profit=-100.0, realized_r=-2.0, close_minutes_offset=4), # cum: -100, -2.0R (dd: 200, 4.0R)
    ]

    metrics = PerformanceAnalyzer.analyze(trades, min_sample_size=4)

    assert metrics.cumulative_monetary_series == [100.0, -50.0, 0.0, -100.0]
    assert metrics.max_drawdown_monetary == 200.0
    assert metrics.recovery_factor == -0.5
    assert metrics.max_drawdown_duration_trades == 3
    assert metrics.max_drawdown_duration_days >= 0.0
    # 4 trades: +100 (high), -50 (underwater), 0 (underwater), -100 (underwater) -> 75.0% underwater, 1 high
    assert metrics.underwater_pct == 75.0
    assert metrics.equity_highs_count == 1

    assert metrics.cumulative_r_series == [2.0, -1.0, 0.0, -2.0]
    assert metrics.drawdown_r_series == [0.0, 3.0, 2.0, 4.0]
    assert metrics.max_drawdown_r == 4.0
    assert metrics.current_drawdown_r == 4.0
    assert metrics.current_drawdown_monetary == 200.0
    assert metrics.current_streak_count == -1
    assert metrics.is_at_equity_high is False
    assert metrics.calmar_ratio == -0.5
    assert metrics.gain_to_pain_ratio == -0.4


def test_duration_metrics_and_undefined_recovery_factor():
    trades = [create_sample_trade(profit=100.0, realized_r=1.0)]
    metrics = PerformanceAnalyzer.analyze(trades)
    assert metrics.avg_duration_minutes == 30.0
    assert metrics.median_duration_minutes == 30.0
    assert metrics.trades_with_duration == 1
    assert metrics.avg_winner_duration_minutes == 30.0
    assert metrics.avg_loser_duration_minutes is None
    assert metrics.duration_asymmetry_ratio is None
    assert metrics.recovery_factor is None
    assert metrics.calmar_ratio is None
    assert metrics.gain_to_pain_ratio is None


def test_winner_vs_loser_holding_duration_asymmetry():
    t1 = create_sample_trade(profit=100.0, realized_r=1.0, close_minutes_offset=10)
    t1.close_time = t1.open_time + timedelta(minutes=60)  # 60m winner

    t2 = create_sample_trade(profit=-50.0, realized_r=-1.0, close_minutes_offset=100)
    t2.close_time = t2.open_time + timedelta(minutes=20)  # 20m loser

    metrics = PerformanceAnalyzer.analyze([t1, t2], min_sample_size=2)
    assert metrics.avg_winner_duration_minutes == 60.0
    assert metrics.avg_loser_duration_minutes == 20.0
    assert metrics.duration_asymmetry_ratio == 3.0


def test_streak_counters():
    """Verify maximum consecutive win and loss streak calculations."""
    profits = [10.0, 20.0, 30.0, -10.0, -20.0, 15.0, -5.0, -5.0, -5.0, -5.0]
    trades = [create_sample_trade(profit=p, close_minutes_offset=i) for i, p in enumerate(profits)]

    metrics = PerformanceAnalyzer.analyze(trades, min_sample_size=10)

    assert metrics.max_consecutive_wins == 3
    assert metrics.max_consecutive_losses == 4
    assert metrics.current_streak_count == -4
    # Longest streak (4 x -5 = -20) is cheaper than the 2-loss streak (-10 + -20 = -30)
    assert metrics.worst_losing_streak_loss == 30.0
    assert metrics.best_winning_streak_profit == 60.0  # 10 + 20 + 30


def test_sl_protection_and_oversized_losses():
    t1 = create_sample_trade(profit=100.0, realized_r=1.0, close_minutes_offset=1)
    t1.initial_sl = 1.0950

    t2 = create_sample_trade(profit=-200.0, realized_r=-2.0, close_minutes_offset=2)
    t2.initial_sl = 1.0950  # oversized loss (< -1.25R)

    t3 = create_sample_trade(profit=-100.0, realized_r=-1.0, close_minutes_offset=3)
    t3.initial_sl = None  # unprotected trade

    t4 = create_sample_trade(profit=-150.0, realized_r=-1.5, close_minutes_offset=4)
    t4.initial_sl = 1.0950  # oversized loss (< -1.25R)

    metrics = PerformanceAnalyzer.analyze([t1, t2, t3, t4], min_sample_size=4)
    assert metrics.sl_protection_rate == 75.0
    assert metrics.unprotected_trades_count == 1
    assert metrics.oversized_losses_count == 2
    assert metrics.oversized_losses_cost == 350.0


def test_sl_protection_and_oversized_loss_breaches():
    t1 = create_sample_trade(profit=100.0, realized_r=1.0, close_minutes_offset=1)
    t1.initial_sl = 1.0950

    t2 = create_sample_trade(profit=-100.0, realized_r=-1.0, close_minutes_offset=2)
    t2.initial_sl = 1.0950  # normal -1R loss

    t3 = create_sample_trade(profit=-180.0, realized_r=-1.8, close_minutes_offset=3)
    t3.initial_sl = 1.0950  # oversized loss (<-1.25R)

    t4 = create_sample_trade(profit=-50.0, realized_r=None, close_minutes_offset=4)
    t4.initial_sl = None  # unprotected trade

    metrics = PerformanceAnalyzer.analyze([t1, t2, t3, t4], min_sample_size=4)
    assert metrics.sl_protection_rate == 75.0
    assert metrics.unprotected_trades_count == 1
    assert metrics.oversized_losses_count == 1
    assert metrics.oversized_losses_cost == 180.0


def test_sl_protection_and_oversized_loss_breaches():
    t1 = create_sample_trade(profit=100.0, realized_r=1.0, close_minutes_offset=1)
    t1.initial_sl = 1.0950

    t2 = create_sample_trade(profit=-100.0, realized_r=-1.0, close_minutes_offset=2)
    t2.initial_sl = 1.0950  # normal -1R loss

    t3 = create_sample_trade(profit=-180.0, realized_r=-1.8, close_minutes_offset=3)
    t3.initial_sl = 1.0950  # oversized loss (<-1.25R)

    t4 = create_sample_trade(profit=-50.0, realized_r=None, close_minutes_offset=4)
    t4.initial_sl = None  # unprotected trade

    metrics = PerformanceAnalyzer.analyze([t1, t2, t3, t4], min_sample_size=4)
    assert metrics.sl_protection_rate == 75.0
    assert metrics.unprotected_trades_count == 1
    assert metrics.oversized_losses_count == 1
    assert metrics.oversized_losses_cost == 180.0


def test_daily_consistency_and_prop_firm_concentration():
    # Day 1: +300, Day 2: +100, Day 3: -100 -> Net = 300, 3 trading days, 2 green (66.7%), best day = 300/300 = 100.0%
    t1 = create_sample_trade(profit=200.0, realized_r=2.0, close_minutes_offset=10)
    t2 = create_sample_trade(profit=100.0, realized_r=1.0, close_minutes_offset=20)
    t3 = create_sample_trade(profit=100.0, realized_r=1.0, close_minutes_offset=1440 + 10)
    t4 = create_sample_trade(profit=-100.0, realized_r=-1.0, close_minutes_offset=2880 + 10)

    metrics = PerformanceAnalyzer.analyze([t1, t2, t3, t4], min_sample_size=4)
    assert metrics.trading_days_count == 3
    assert metrics.profitable_days_pct == 66.7
    assert metrics.best_day_profit_share == 100.0
    assert metrics.best_day_profit == 300.0
    assert metrics.worst_day_loss == -100.0
    assert metrics.avg_daily_pnl == 100.0
    # 4 trades across 3 days: Day 1 has 2 trades, Day 2 has 1, Day 3 has 1 -> avg 1.33, peak 2
    assert metrics.avg_trades_per_day == 1.33
    assert metrics.max_trades_in_single_day == 2


def test_planned_rr_and_winner_capture_efficiency():
    t1 = create_sample_trade(profit=150.0, realized_r=1.5, close_minutes_offset=1)
    t1.planned_rr = 2.0  # captured 1.5 / 2.0 = 75%

    t2 = create_sample_trade(profit=300.0, realized_r=3.0, close_minutes_offset=2)
    t2.planned_rr = 3.0  # captured 3.0 / 3.0 = 100%

    t3 = create_sample_trade(profit=-100.0, realized_r=-1.0, close_minutes_offset=3)
    t3.planned_rr = 4.0  # loser; included in avg_planned_rr, excluded from winner capture

    metrics = PerformanceAnalyzer.analyze([t1, t2, t3], min_sample_size=3)
    assert metrics.trades_with_planned_rr == 3
    assert metrics.avg_planned_rr == 3.0
    # winners sum realized_r = 4.5, sum planned_rr = 5.0 -> 90.0%
    assert metrics.winner_rr_capture_pct == 90.0


def test_execution_cost_and_fee_drag_metrics():
    t1 = create_sample_trade(profit=200.0, realized_r=2.0, close_minutes_offset=1)
    t1.commission = -10.0
    t1.swap = -5.0
    t1.fee = -5.0  # net_profit = 180.0

    t2 = create_sample_trade(profit=-80.0, realized_r=-1.0, close_minutes_offset=2)
    t2.commission = -10.0
    t2.swap = 0.0
    t2.fee = 0.0   # net_profit = -90.0

    metrics = PerformanceAnalyzer.analyze([t1, t2], min_sample_size=2)
    assert metrics.total_commission == -20.0
    assert metrics.total_swap == -5.0
    assert metrics.total_fees == -5.0
    assert metrics.total_execution_costs == -30.0
    # gross_profit = 180.0, total_execution_costs = -30.0 -> 30 / 180 * 100 = 16.67%
    assert metrics.cost_drag_pct == 16.67


def test_outlier_dependence_metrics():
    trades = [
        create_sample_trade(profit=100.0, realized_r=2.0, close_minutes_offset=1),
        create_sample_trade(profit=50.0, realized_r=1.0, close_minutes_offset=2),
        create_sample_trade(profit=30.0, realized_r=0.5, close_minutes_offset=3),
        create_sample_trade(profit=20.0, realized_r=0.4, close_minutes_offset=4),
        create_sample_trade(profit=-30.0, realized_r=-1.0, close_minutes_offset=5),
    ]
    metrics = PerformanceAnalyzer.analyze(trades, min_sample_size=5)
    # gross_profit = 200.0, net_profit = 170.0, top 3 = 100+50+30 = 180.0 (90.0%)
    assert metrics.best_trade_profit_share == 50.0
    assert metrics.net_profit_ex_best == 70.0
    assert metrics.top_3_trades_profit_share == 90.0
    assert metrics.net_profit_ex_top_3 == -10.0

    losing = PerformanceAnalyzer.analyze(
        [create_sample_trade(profit=-30.0, realized_r=-1.0)], min_sample_size=1
    )
    assert losing.best_trade_profit_share is None
    assert losing.net_profit_ex_best is None
    assert losing.top_3_trades_profit_share is None
    assert losing.net_profit_ex_top_3 is None


def test_worst_losing_streak_cost_in_r():
    trades = [
        create_sample_trade(profit=100.0, realized_r=2.0, close_minutes_offset=1),
        create_sample_trade(profit=-150.0, realized_r=-3.0, close_minutes_offset=2),
        create_sample_trade(profit=-50.0, realized_r=-1.0, close_minutes_offset=3),
        create_sample_trade(profit=50.0, realized_r=1.0, close_minutes_offset=4),
        create_sample_trade(profit=-100.0, realized_r=-2.0, close_minutes_offset=5),
    ]
    metrics = PerformanceAnalyzer.analyze(trades, min_sample_size=5)
    assert metrics.worst_losing_streak_loss == 200.0
    assert metrics.worst_losing_streak_r == 4.0


def test_profitability_verdicts():
    """Verify sample size thresholds and edge verdict classifications."""
    # Insufficient sample (< 30 trades)
    small_sample = [create_sample_trade(profit=10.0, realized_r=1.0, close_minutes_offset=i) for i in range(10)]
    m_small = PerformanceAnalyzer.analyze(small_sample, min_sample_size=30)
    assert m_small.verdict == ProfitabilityVerdict.INSUFFICIENT_DATA
    assert m_small.is_sample_sufficient is False

    # Positive Expectancy (30 winning trades)
    pos_sample = [create_sample_trade(profit=20.0, realized_r=1.0, close_minutes_offset=i) for i in range(30)]
    m_pos = PerformanceAnalyzer.analyze(pos_sample, min_sample_size=30)
    assert m_pos.verdict == ProfitabilityVerdict.POSITIVE_EXPECTANCY
    assert m_pos.is_sample_sufficient is True

    # Negative Expectancy (30 losing trades)
    neg_sample = [create_sample_trade(profit=-20.0, realized_r=-1.0, close_minutes_offset=i) for i in range(30)]
    m_neg = PerformanceAnalyzer.analyze(neg_sample, min_sample_size=30)
    assert m_neg.verdict == ProfitabilityVerdict.NEGATIVE_EXPECTANCY

    # Break Even Expectancy
    be_sample = [
        create_sample_trade(profit=20.0 if i % 2 == 0 else -20.0, realized_r=0.02 if i % 2 == 0 else -0.02, close_minutes_offset=i)
        for i in range(30)
    ]
    m_be = PerformanceAnalyzer.analyze(be_sample, min_sample_size=30)
    assert m_be.verdict == ProfitabilityVerdict.BREAK_EVEN


def test_missing_sl_handling():
    """Verify trades without realized_r are excluded from R metrics but included in monetary metrics."""
    trades = [
        create_sample_trade(profit=100.0, realized_r=2.0, close_minutes_offset=1),
        create_sample_trade(profit=50.0, realized_r=None, close_minutes_offset=2),
        create_sample_trade(profit=-30.0, realized_r=-1.0, close_minutes_offset=3),
    ]

    metrics = PerformanceAnalyzer.analyze(trades, min_sample_size=3)

    assert metrics.total_trades == 3
    assert metrics.net_profit == 120.0
    assert metrics.trades_with_r == 2
    assert metrics.net_r == 1.0


def test_reproducibility():
    """Verify running analyzer on identical dataset yields identical results."""
    trades = [
        create_sample_trade(profit=100.0, realized_r=2.0, close_minutes_offset=1),
        create_sample_trade(profit=-50.0, realized_r=-1.0, close_minutes_offset=2),
    ]

    res1 = PerformanceAnalyzer.analyze(trades)
    res2 = PerformanceAnalyzer.analyze(trades)

    assert res1 == res2


def test_sqn_calculation():
    """Verify System Quality Number (SQN) calculation and ratings."""
    # Under 5 trades with R -> SQN is None
    small_sample = [
        create_sample_trade(profit=100.0, realized_r=1.0, close_minutes_offset=1),
        create_sample_trade(profit=100.0, realized_r=1.0, close_minutes_offset=2),
    ]
    m_small = PerformanceAnalyzer.analyze(small_sample)
    assert m_small.sqn is None
    assert m_small.sqn_rating is None

    # Consistent winning trades -> positive SQN
    good_trades = [
        create_sample_trade(profit=120.0, realized_r=2.0, close_minutes_offset=1),
        create_sample_trade(profit=150.0, realized_r=2.5, close_minutes_offset=2),
        create_sample_trade(profit=100.0, realized_r=1.8, close_minutes_offset=3),
        create_sample_trade(profit=130.0, realized_r=2.2, close_minutes_offset=4),
        create_sample_trade(profit=140.0, realized_r=2.1, close_minutes_offset=5),
        create_sample_trade(profit=110.0, realized_r=1.9, close_minutes_offset=6),
    ]
    m_good = PerformanceAnalyzer.analyze(good_trades)
    assert m_good.sqn is not None
    assert m_good.sqn >= 2.0
    assert m_good.sqn_rating in ("Good", "Excellent", "Superb", "Holy Grail")

    # Consistent losing trades -> negative SQN and Poor rating
    bad_trades = [
        create_sample_trade(profit=-100.0, realized_r=-1.0, close_minutes_offset=1),
        create_sample_trade(profit=-120.0, realized_r=-1.2, close_minutes_offset=2),
        create_sample_trade(profit=-50.0, realized_r=-0.8, close_minutes_offset=3),
        create_sample_trade(profit=-80.0, realized_r=-0.9, close_minutes_offset=4),
        create_sample_trade(profit=20.0, realized_r=0.2, close_minutes_offset=5),
    ]
    m_bad = PerformanceAnalyzer.analyze(bad_trades)
    assert m_bad.sqn is not None
    assert m_bad.sqn < 1.6
    assert m_bad.sqn_rating == "Poor"
