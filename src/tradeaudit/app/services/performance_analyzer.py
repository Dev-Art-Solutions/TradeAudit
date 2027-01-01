"""
Core Performance Analytics service for TradeAudit.
Calculates statistical performance metrics, win/loss rates, R-multiples, expectancy, drawdowns, and streaks.
"""

from typing import List, Optional
import math
import statistics
from datetime import datetime

from tradeaudit.domain.models import Trade
from tradeaudit.domain.analytics import PerformanceMetrics, ProfitabilityVerdict


class PerformanceAnalyzer:
    """Service for computing trading statistics, performance analytics, and profitability edge verdicts."""

    @staticmethod
    def analyze(trades: List[Trade], min_sample_size: int = 30) -> PerformanceMetrics:
        """
        Analyze a list of trades and compute complete performance metrics.

        Args:
            trades: List of Trade entities (open or closed).
            min_sample_size: Minimum closed trade sample size required for valid statistical verdicts.

        Returns:
            PerformanceMetrics dataclass populated with computed statistics.
        """
        # Filter and sort closed trades chronologically
        closed_trades = [t for t in trades if t.status and t.status.upper() == "CLOSED"]
        closed_trades.sort(
            key=lambda t: t.close_time or t.open_time or datetime.min
        )

        total_trades = len(closed_trades)
        is_sample_sufficient = total_trades >= min_sample_size

        if total_trades == 0:
            return PerformanceMetrics(
                total_trades=0,
                min_sample_size=min_sample_size,
                is_sample_sufficient=False,
                verdict=ProfitabilityVerdict.INSUFFICIENT_DATA
            )

        winning_trades = [t for t in closed_trades if t.net_profit > 0]
        losing_trades = [t for t in closed_trades if t.net_profit < 0]
        breakeven_trades = [t for t in closed_trades if t.net_profit == 0]

        win_count = len(winning_trades)
        loss_count = len(losing_trades)
        be_count = len(breakeven_trades)

        win_rate = round(win_count / total_trades, 4)
        loss_rate = round(loss_count / total_trades, 4)

        net_profit = round(sum(t.net_profit for t in closed_trades), 2)
        gross_profit = round(sum(t.net_profit for t in winning_trades), 2)
        gross_loss = round(sum(abs(t.net_profit) for t in losing_trades), 2)

        total_commission = round(sum(t.commission for t in closed_trades), 2)
        total_swap = round(sum(t.swap for t in closed_trades), 2)
        total_fees = round(sum(t.fee for t in closed_trades), 2)
        total_execution_costs = round(total_commission + total_swap + total_fees, 2)
        cost_drag_pct: Optional[float] = None
        if gross_profit > 0:
            cost_drag_pct = round(max(0.0, -total_execution_costs) / gross_profit * 100.0, 2)

        profit_factor: Optional[float] = None
        if gross_loss > 0:
            profit_factor = round(gross_profit / gross_loss, 4)

        avg_win_monetary = round(gross_profit / win_count, 2) if win_count > 0 else 0.0
        avg_loss_monetary = round(gross_loss / loss_count, 2) if loss_count > 0 else 0.0
        expectancy_monetary = round(net_profit / total_trades, 2)

        # Outlier dependence: how much of the edge rests on the single best / top-3 trades
        best_trade_profit_share: Optional[float] = None
        net_profit_ex_best: Optional[float] = None
        top_3_trades_profit_share: Optional[float] = None
        net_profit_ex_top_3: Optional[float] = None
        if win_count > 0 and gross_profit > 0:
            sorted_win_profits = sorted((t.net_profit for t in winning_trades), reverse=True)
            best_profit = sorted_win_profits[0]
            best_trade_profit_share = round(best_profit / gross_profit * 100.0, 2)
            net_profit_ex_best = round(net_profit - best_profit, 2)
            top_3_profit = sum(sorted_win_profits[:3])
            top_3_trades_profit_share = round(top_3_profit / gross_profit * 100.0, 2)
            net_profit_ex_top_3 = round(net_profit - top_3_profit, 2)

        # Daily consistency & Prop Firm concentration metrics
        daily_pnl_map: dict = {}
        daily_counts_map: dict = {}
        for t in closed_trades:
            dt_ref = t.close_time or t.open_time
            if dt_ref is not None:
                d_key = dt_ref.date()
                daily_pnl_map[d_key] = daily_pnl_map.get(d_key, 0.0) + t.net_profit
                daily_counts_map[d_key] = daily_counts_map.get(d_key, 0) + 1
        trading_days_count = len(daily_pnl_map)
        profitable_days_pct: Optional[float] = None
        best_day_profit_share: Optional[float] = None
        best_day_profit: Optional[float] = None
        worst_day_loss: Optional[float] = None
        avg_daily_pnl: Optional[float] = None
        avg_trades_per_day: Optional[float] = None
        max_trades_in_single_day: int = 0
        if trading_days_count > 0:
            profitable_days = sum(1 for v in daily_pnl_map.values() if v > 0)
            profitable_days_pct = round((profitable_days / trading_days_count) * 100.0, 1)
            max_day_pnl = max(daily_pnl_map.values())
            min_day_pnl = min(daily_pnl_map.values())
            best_day_profit = round(max_day_pnl, 2)
            worst_day_loss = round(min_day_pnl, 2)
            avg_daily_pnl = round(net_profit / trading_days_count, 2)
            avg_trades_per_day = round(sum(daily_counts_map.values()) / trading_days_count, 2)
            max_trades_in_single_day = max(daily_counts_map.values())
            if net_profit > 0 and max_day_pnl > 0:
                best_day_profit_share = round((max_day_pnl / net_profit) * 100.0, 1)

        payoff_ratio: Optional[float] = None
        breakeven_win_rate: Optional[float] = None
        win_rate_cushion_pct: Optional[float] = None
        if avg_loss_monetary > 0:
            payoff_ratio = round(avg_win_monetary / avg_loss_monetary, 2)
            breakeven_win_rate = round(1.0 / (1.0 + payoff_ratio), 4)
            win_rate_cushion_pct = round((win_rate - breakeven_win_rate) * 100.0, 1)

        durations = [
            (t.close_time - t.open_time).total_seconds() / 60.0
            for t in closed_trades
            if t.open_time is not None and t.close_time is not None and t.close_time >= t.open_time
        ]
        winner_durations = [
            (t.close_time - t.open_time).total_seconds() / 60.0
            for t in winning_trades
            if t.open_time is not None and t.close_time is not None and t.close_time >= t.open_time
        ]
        loser_durations = [
            (t.close_time - t.open_time).total_seconds() / 60.0
            for t in losing_trades
            if t.open_time is not None and t.close_time is not None and t.close_time >= t.open_time
        ]
        avg_winner_duration_minutes = (
            round(sum(winner_durations) / len(winner_durations), 2) if winner_durations else None
        )
        avg_loser_duration_minutes = (
            round(sum(loser_durations) / len(loser_durations), 2) if loser_durations else None
        )
        duration_asymmetry_ratio: Optional[float] = (
            round(avg_winner_duration_minutes / avg_loser_duration_minutes, 2)
            if (avg_winner_duration_minutes is not None and avg_loser_duration_minutes is not None and avg_loser_duration_minutes > 0)
            else None
        )

        # R-Multiple metrics
        trades_with_r_list = [t for t in closed_trades if t.realized_r is not None]
        trades_with_r = len(trades_with_r_list)
        net_r = round(sum(t.realized_r for t in trades_with_r_list), 4)

        winning_r_list = [t.realized_r for t in trades_with_r_list if t.realized_r is not None and t.realized_r > 0]
        losing_r_list = [abs(t.realized_r) for t in trades_with_r_list if t.realized_r is not None and t.realized_r < 0]

        avg_win_r = round(sum(winning_r_list) / len(winning_r_list), 4) if winning_r_list else 0.0
        avg_loss_r = round(sum(losing_r_list) / len(losing_r_list), 4) if losing_r_list else 0.0
        all_r_vals = [t.realized_r for t in trades_with_r_list if t.realized_r is not None]
        best_trade_r: Optional[float] = round(max(all_r_vals), 3) if all_r_vals else None
        worst_trade_r: Optional[float] = round(min(all_r_vals), 3) if all_r_vals else None
        stdev_r: Optional[float] = round(statistics.stdev(all_r_vals), 3) if len(all_r_vals) >= 2 else None

        if trades_with_r > 0:
            expectancy_r = round(net_r / trades_with_r, 4)
        else:
            expectancy_r = 0.0

        # Planned R:R and Winner Target Capture Efficiency
        planned_rr_trades = [
            t for t in closed_trades
            if t.planned_rr is not None and t.planned_rr > 0
        ]
        trades_with_planned_rr = len(planned_rr_trades)
        avg_planned_rr: Optional[float] = (
            round(sum(t.planned_rr for t in planned_rr_trades if t.planned_rr is not None) / trades_with_planned_rr, 2)
            if trades_with_planned_rr > 0 else None
        )
        winner_capture_trades = [
            t for t in winning_trades
            if t.planned_rr is not None and t.planned_rr > 0 and t.realized_r is not None
        ]
        winner_rr_capture_pct: Optional[float] = None
        if winner_capture_trades:
            sum_planned = sum(t.planned_rr for t in winner_capture_trades if t.planned_rr is not None)
            sum_realized = sum(t.realized_r for t in winner_capture_trades if t.realized_r is not None)
            if sum_planned > 0:
                winner_rr_capture_pct = round((sum_realized / sum_planned) * 100.0, 1)

        # Cumulative and Drawdown series
        cumulative_monetary_series: List[float] = []
        cumulative_r_series: List[float] = []
        drawdown_r_series: List[float] = []

        curr_monetary = 0.0
        curr_r = 0.0

        peak_monetary = 0.0
        max_drawdown_monetary = 0.0

        peak_r = 0.0
        max_drawdown_r = 0.0

        # Drawdown duration tracking (in trades and days)
        max_dd_duration_trades = 0
        curr_dd_duration_trades = 0
        max_dd_duration_days = 0.0
        peak_time: Optional[datetime] = None
        underwater_trades_count = 0
        equity_highs_count = 0

        for t in closed_trades:
            curr_monetary += t.net_profit
            cum_mon_rounded = round(curr_monetary, 2)
            cumulative_monetary_series.append(cum_mon_rounded)

            time_ref = t.close_time or t.open_time

            if cum_mon_rounded >= peak_monetary:
                if cum_mon_rounded > 0:
                    equity_highs_count += 1
                peak_monetary = cum_mon_rounded
                peak_time = time_ref
                curr_dd_duration_trades = 0
            else:
                underwater_trades_count += 1
                curr_dd_duration_trades += 1
                if curr_dd_duration_trades > max_dd_duration_trades:
                    max_dd_duration_trades = curr_dd_duration_trades
                if peak_time and time_ref and time_ref >= peak_time:
                    diff_days = (time_ref - peak_time).total_seconds() / 86400.0
                    if diff_days > max_dd_duration_days:
                        max_dd_duration_days = round(diff_days, 1)

            dd_mon = peak_monetary - cum_mon_rounded
            if dd_mon > max_drawdown_monetary:
                max_drawdown_monetary = dd_mon

            if t.realized_r is not None:
                curr_r += t.realized_r
            cum_r_rounded = round(curr_r, 4)
            cumulative_r_series.append(cum_r_rounded)

            if cum_r_rounded > peak_r:
                peak_r = cum_r_rounded
            dd_r = round(peak_r - cum_r_rounded, 4)
            drawdown_r_series.append(dd_r)
            if dd_r > max_drawdown_r:
                max_drawdown_r = dd_r

        # Consecutive Win / Loss Streaks
        max_consecutive_wins = 0
        curr_consecutive_wins = 0

        max_consecutive_losses = 0
        curr_consecutive_losses = 0

        # Capital cost of the most expensive consecutive losing streak & gain of best winning streak
        curr_streak_loss_monetary = 0.0
        curr_streak_loss_r = 0.0
        worst_losing_streak_loss = 0.0
        worst_losing_streak_r = 0.0
        curr_streak_win_monetary = 0.0
        curr_streak_win_r = 0.0
        best_winning_streak_profit = 0.0
        best_winning_streak_r = 0.0

        for t in closed_trades:
            if t.net_profit > 0:
                curr_consecutive_wins += 1
                if curr_consecutive_wins > max_consecutive_wins:
                    max_consecutive_wins = curr_consecutive_wins
                curr_consecutive_losses = 0
                curr_streak_loss_monetary = 0.0
                curr_streak_loss_r = 0.0
                curr_streak_win_monetary += t.net_profit
                if t.realized_r is not None:
                    curr_streak_win_r += t.realized_r
                if curr_streak_win_monetary > best_winning_streak_profit:
                    best_winning_streak_profit = curr_streak_win_monetary
                if curr_streak_win_r > best_winning_streak_r:
                    best_winning_streak_r = curr_streak_win_r
            elif t.net_profit < 0:
                curr_consecutive_losses += 1
                if curr_consecutive_losses > max_consecutive_losses:
                    max_consecutive_losses = curr_consecutive_losses
                curr_consecutive_wins = 0
                curr_streak_win_monetary = 0.0
                curr_streak_win_r = 0.0
                curr_streak_loss_monetary += abs(t.net_profit)
                if t.realized_r is not None:
                    curr_streak_loss_r += abs(t.realized_r)
                if curr_streak_loss_monetary > worst_losing_streak_loss:
                    worst_losing_streak_loss = curr_streak_loss_monetary
                if curr_streak_loss_r > worst_losing_streak_r:
                    worst_losing_streak_r = curr_streak_loss_r
            else:
                curr_consecutive_wins = 0
                curr_consecutive_losses = 0
                curr_streak_loss_monetary = 0.0
                curr_streak_loss_r = 0.0
                curr_streak_win_monetary = 0.0
                curr_streak_win_r = 0.0

        avg_r = round(net_r / trades_with_r, 4) if trades_with_r > 0 else 0.0

        # System Quality Number (Van Tharp SQN = sqrt(N) * (Mean R / StdDev R))
        sqn: Optional[float] = None
        sqn_rating: Optional[str] = None
        r_list = [t.realized_r for t in trades_with_r_list if t.realized_r is not None]
        if len(r_list) >= 5:
            mean_r = sum(r_list) / len(r_list)
            try:
                stdev_r = statistics.stdev(r_list)
            except Exception:
                stdev_r = 0.0

            if stdev_r > 1e-6:
                raw_sqn = math.sqrt(len(r_list)) * (mean_r / stdev_r)
                sqn = round(raw_sqn, 2)
                if sqn < 1.6:
                    sqn_rating = "Poor"
                elif sqn < 2.0:
                    sqn_rating = "Average"
                elif sqn < 3.0:
                    sqn_rating = "Good"
                elif sqn < 5.0:
                    sqn_rating = "Excellent"
                elif sqn < 7.0:
                    sqn_rating = "Superb"
                else:
                    sqn_rating = "Holy Grail"
            else:
                sqn = round(math.sqrt(len(r_list)) * (1.0 if mean_r > 0 else -1.0), 2)
                sqn_rating = "Good" if mean_r > 0 else "Poor"

        # Risk Percentage & Stop-Loss Protection / Oversized Loss Tail Breaches
        trades_with_risk = [t for t in closed_trades if t.risk_percentage is not None]
        avg_risk_percentage = (
            round(sum(t.risk_percentage for t in trades_with_risk) / len(trades_with_risk), 2)
            if trades_with_risk else 0.0
        )
        sl_protected_count = sum(
            1 for t in closed_trades if t.initial_sl is not None and t.initial_sl > 0
        )
        unprotected_trades_count = total_trades - sl_protected_count
        sl_protection_rate: Optional[float] = round((sl_protected_count / total_trades) * 100.0, 1)
        oversized_losses = [
            t for t in losing_trades
            if t.realized_r is not None and t.realized_r < -1.25
        ]
        oversized_losses_count = len(oversized_losses)
        oversized_losses_cost = round(sum(abs(t.net_profit) for t in oversized_losses), 2)

        # Stop-Loss Protection & Oversized Loss Tail Breach
        sl_protected_count = sum(1 for t in closed_trades if t.initial_sl is not None and t.initial_sl > 0)
        unprotected_trades_count = total_trades - sl_protected_count
        sl_protection_rate = round((sl_protected_count / total_trades) * 100.0, 1) if total_trades > 0 else 0.0
        oversized_losses = [
            t for t in losing_trades
            if t.realized_r is not None and t.realized_r < -1.25
        ]
        oversized_losses_count = len(oversized_losses)
        oversized_losses_cost = round(sum(abs(t.net_profit) for t in oversized_losses), 2)

        # Verdict calculation
        if not is_sample_sufficient:
            verdict = ProfitabilityVerdict.INSUFFICIENT_DATA
        else:
            eval_val = expectancy_r if trades_with_r > 0 else expectancy_monetary
            threshold_high = 0.05 if trades_with_r > 0 else 0.01
            threshold_low = -0.05 if trades_with_r > 0 else -0.01

            if eval_val > threshold_high:
                verdict = ProfitabilityVerdict.POSITIVE_EXPECTANCY
            elif eval_val < threshold_low:
                verdict = ProfitabilityVerdict.NEGATIVE_EXPECTANCY
            else:
                verdict = ProfitabilityVerdict.BREAK_EVEN

        return PerformanceMetrics(
            total_trades=total_trades,
            winning_trades=win_count,
            losing_trades=loss_count,
            breakeven_trades=be_count,
            win_rate=win_rate,
            loss_rate=loss_rate,
            net_profit=net_profit,
            gross_profit=gross_profit,
            gross_loss=gross_loss,
            total_commission=total_commission,
            total_swap=total_swap,
            total_fees=total_fees,
            total_execution_costs=total_execution_costs,
            cost_drag_pct=cost_drag_pct,
            profit_factor=profit_factor,
            net_r=net_r,
            trades_with_r=trades_with_r,
            avg_win_monetary=avg_win_monetary,
            avg_loss_monetary=avg_loss_monetary,
            avg_win_r=avg_win_r,
            avg_loss_r=avg_loss_r,
            avg_r=avg_r,
            best_trade_r=best_trade_r,
            worst_trade_r=worst_trade_r,
            stdev_r=stdev_r,
            payoff_ratio=payoff_ratio,
            breakeven_win_rate=breakeven_win_rate,
            win_rate_cushion_pct=win_rate_cushion_pct,
            avg_planned_rr=avg_planned_rr,
            winner_rr_capture_pct=winner_rr_capture_pct,
            trades_with_planned_rr=trades_with_planned_rr,
            avg_risk_percentage=avg_risk_percentage,
            expectancy_r=expectancy_r,
            expectancy_monetary=expectancy_monetary,
            best_trade_profit_share=best_trade_profit_share,
            net_profit_ex_best=net_profit_ex_best,
            top_3_trades_profit_share=top_3_trades_profit_share,
            net_profit_ex_top_3=net_profit_ex_top_3,
            trading_days_count=trading_days_count,
            profitable_days_pct=profitable_days_pct,
            best_day_profit_share=best_day_profit_share,
            best_day_profit=best_day_profit,
            worst_day_loss=worst_day_loss,
            avg_daily_pnl=avg_daily_pnl,
            avg_trades_per_day=avg_trades_per_day,
            max_trades_in_single_day=max_trades_in_single_day,
            sl_protection_rate=sl_protection_rate,
            unprotected_trades_count=unprotected_trades_count,
            oversized_losses_count=oversized_losses_count,
            oversized_losses_cost=oversized_losses_cost,
            max_drawdown_r=round(max_drawdown_r, 4),
            max_drawdown_monetary=round(max_drawdown_monetary, 2),
            current_drawdown_r=(drawdown_r_series[-1] if drawdown_r_series else 0.0),
            current_drawdown_monetary=(
                round(peak_monetary - cumulative_monetary_series[-1], 2)
                if cumulative_monetary_series else 0.0
            ),
            current_streak_count=(
                curr_consecutive_wins if curr_consecutive_wins > 0
                else (-curr_consecutive_losses if curr_consecutive_losses > 0 else 0)
            ),
            is_at_equity_high=bool(
                cumulative_monetary_series
                and cumulative_monetary_series[-1] > 0
                and round(peak_monetary - cumulative_monetary_series[-1], 2) == 0.0
            ),
            recovery_factor=(
                round(net_profit / max_drawdown_monetary, 4)
                if max_drawdown_monetary > 0 else None
            ),
            calmar_ratio=(
                round(net_r / max_drawdown_r, 4)
                if max_drawdown_r > 0 and trades_with_r > 0 else None
            ),
            gain_to_pain_ratio=(
                round(net_profit / gross_loss, 4)
                if gross_loss > 0 else None
            ),
            avg_duration_minutes=(round(sum(durations) / len(durations), 2) if durations else None),
            median_duration_minutes=(round(statistics.median(durations), 2) if durations else None),
            trades_with_duration=len(durations),
            avg_winner_duration_minutes=avg_winner_duration_minutes,
            avg_loser_duration_minutes=avg_loser_duration_minutes,
            duration_asymmetry_ratio=duration_asymmetry_ratio,
            max_consecutive_wins=max_consecutive_wins,
            max_consecutive_losses=max_consecutive_losses,
            worst_losing_streak_loss=round(worst_losing_streak_loss, 2),
            worst_losing_streak_r=round(worst_losing_streak_r, 4),
            best_winning_streak_profit=round(best_winning_streak_profit, 2),
            best_winning_streak_r=round(best_winning_streak_r, 4),
            max_drawdown_duration_trades=max_dd_duration_trades,
            max_drawdown_duration_days=max_dd_duration_days,
            underwater_pct=round((underwater_trades_count / total_trades) * 100.0, 1),
            equity_highs_count=equity_highs_count,
            sqn=sqn,
            sqn_rating=sqn_rating,
            verdict=verdict,
            min_sample_size=min_sample_size,
            is_sample_sufficient=is_sample_sufficient,
            cumulative_r_series=cumulative_r_series,
            drawdown_r_series=drawdown_r_series,
            cumulative_monetary_series=cumulative_monetary_series,
        )

    @classmethod
    def analyze_by_symbol(cls, trades: List[Trade]) -> dict:
        """Group trades by symbol and compute metrics for each symbol."""
        symbols_map = {}
        for t in trades:
            sym = t.symbol.upper() if t.symbol else "UNKNOWN"
            if sym not in symbols_map:
                symbols_map[sym] = []
            symbols_map[sym].append(t)

        result = {}
        for sym, sym_trades in symbols_map.items():
            result[sym] = cls.analyze(sym_trades)
        return result

    @classmethod
    def analyze_by_direction(cls, trades: List[Trade]) -> dict:
        """Group trades by direction (BUY vs SELL) and compute metrics."""
        buy_trades = [t for t in trades if t.direction and t.direction.upper() == "BUY"]
        sell_trades = [t for t in trades if t.direction and t.direction.upper() == "SELL"]

        return {
            "BUY": cls.analyze(buy_trades),
            "SELL": cls.analyze(sell_trades)
        }

