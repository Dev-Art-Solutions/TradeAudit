"""
Quantitative Risk Research and Advanced Statistical Analytics Engine.

Provides:
- Monte Carlo Resampling Simulations (trajectory envelopes, MDD distribution, ruin probability)
- Risk of Ruin Analysis (formulaic Brownian approximation & empirical simulation)
- Rolling Window Performance & Edge Stability Analytics
- Bootstrap 95% Confidence Intervals & Statistical Significance
"""

import math
import random
import statistics
from typing import Sequence, List, Dict, Optional, Tuple

from tradeaudit.domain.models import Trade
from tradeaudit.domain.analytics import (
    MonteCarloResult,
    RuinRiskLevel,
    RiskOfRuinAnalysis,
    RiskOfRuinMatrix,
    RiskOfRuinMatrixCell,
    RollingMetricPoint,
    RollingAnalyticsResult,
    BootstrapConfidenceIntervals,
    QuantResearchResult
)


class QuantResearchAnalyzer:
    """Quantitative risk research and statistical simulation service."""

    @staticmethod
    def _extract_closed_r_multiples(trades: Sequence[Trade]) -> List[float]:
        """Extract list of realized R multiples from closed trades with valid R."""
        return [
            float(t.realized_r)
            for t in trades
            if t.status and t.status.upper() == "CLOSED" and t.realized_r is not None
        ]

    def run_monte_carlo(
        self,
        trades: Sequence[Trade],
        num_simulations: int = 1000,
        horizon_trades: Optional[int] = None,
        ruin_threshold_r: float = 10.0,
        target_r: float = 20.0,
        random_seed: Optional[int] = None,
        sampling_method: str = "bootstrap"
    ) -> MonteCarloResult:
        """
        Execute Monte Carlo trade sequence resampling simulations.

        Args:
            trades: List of trade objects.
            num_simulations: Number of resampled path iterations (default: 1000).
            horizon_trades: Length of simulated trade sequence (default: sample length).
            ruin_threshold_r: Max drawdown / loss threshold in R units to measure ruin probability.
            target_r: Target cumulative profit in R units to measure achievement probability.
            random_seed: Optional RNG seed for deterministic reproducibility in tests.
            sampling_method: ``bootstrap`` samples with replacement and estimates
                outcome uncertainty. ``shuffle`` permutes observed trades without
                replacement and estimates sequence risk only.

        Returns:
            MonteCarloResult with percentile paths, drawdown distribution, and probabilities.
        """
        r_list = self._extract_closed_r_multiples(trades)
        if not r_list:
            return MonteCarloResult(
                simulations_count=num_simulations,
                horizon_trades=horizon_trades or 0,
                ruin_threshold_r=ruin_threshold_r,
                target_r=target_r,
                sampling_method=("bootstrap_with_replacement" if sampling_method == "bootstrap" else "shuffle_without_replacement"),
            )

        rng = random.Random(random_seed)
        n_trades = len(r_list)
        horizon = horizon_trades if horizon_trades and horizon_trades > 0 else n_trades
        num_sims = max(10, num_simulations)
        if sampling_method not in {"bootstrap", "shuffle"}:
            raise ValueError("sampling_method must be 'bootstrap' or 'shuffle'")

        # Store cumulative curves: paths[step][sim_idx]
        # Step 0 is starting point 0.0 R
        paths_by_step: List[List[float]] = [[0.0] * num_sims for _ in range(horizon + 1)]
        
        sim_final_rs: List[float] = []
        sim_max_dds: List[float] = []
        sim_worst_losing_streaks: List[int] = []
        ruin_hit_count = 0
        target_hit_count = 0

        for s in range(num_sims):
            cum_r = 0.0
            peak_r = 0.0
            max_dd = 0.0
            current_loss_streak = 0
            worst_loss_streak = 0
            hit_ruin = False
            hit_target = False

            # Draw the whole path's resampled R-values in one batched call.
            # random.choices() (uniform, with replacement) is dramatically faster than
            # calling random.choice() per step - the latter's rejection-sampling internals
            # dominated runtime on real accounts (15M+ calls, ~15-20s on a 5k-trade sync).
            if sampling_method == "bootstrap":
                path_r_values = rng.choices(r_list, k=horizon)
            else:
                path_r_values = []
                while len(path_r_values) < horizon:
                    batch = list(r_list)
                    rng.shuffle(batch)
                    path_r_values.extend(batch)
                path_r_values = path_r_values[:horizon]

            for step in range(1, horizon + 1):
                trade_r = path_r_values[step - 1]
                cum_r += trade_r
                paths_by_step[step][s] = cum_r

                if cum_r > peak_r:
                    peak_r = cum_r
                dd = peak_r - cum_r
                if dd > max_dd:
                    max_dd = dd

                # Losing streak tracking
                if trade_r < 0:
                    current_loss_streak += 1
                    if current_loss_streak > worst_loss_streak:
                        worst_loss_streak = current_loss_streak
                else:
                    current_loss_streak = 0

                if dd >= ruin_threshold_r or cum_r <= -ruin_threshold_r:
                    hit_ruin = True
                if cum_r >= target_r:
                    hit_target = True

            sim_final_rs.append(cum_r)
            sim_max_dds.append(max_dd)
            sim_worst_losing_streaks.append(worst_loss_streak)
            if hit_ruin:
                ruin_hit_count += 1
            if hit_target:
                target_hit_count += 1

        # Calculate percentile curves at each step
        p5_curve: List[float] = []
        p25_curve: List[float] = []
        p50_curve: List[float] = []
        p75_curve: List[float] = []
        p95_curve: List[float] = []

        for step in range(horizon + 1):
            values = sorted(paths_by_step[step])
            p5_curve.append(self._percentile(values, 5))
            p25_curve.append(self._percentile(values, 25))
            p50_curve.append(self._percentile(values, 50))
            p75_curve.append(self._percentile(values, 75))
            p95_curve.append(self._percentile(values, 95))

        sorted_final_rs = sorted(sim_final_rs)
        sorted_max_dds = sorted(sim_max_dds)
        sorted_loss_streaks = sorted(sim_worst_losing_streaks)
        final_r_median_val = round(self._percentile(sorted_final_rs, 50), 2)
        max_dd_median_val = round(self._percentile(sorted_max_dds, 50), 2)
        profit_paths_count = sum(1 for r in sim_final_rs if r > 0)
        median_ret_mdd = (
            round(final_r_median_val / max_dd_median_val, 2)
            if max_dd_median_val > 1e-4 else None
        )

        return MonteCarloResult(
            simulations_count=num_sims,
            horizon_trades=horizon,
            percentile_5th_r=p5_curve,
            percentile_25th_r=p25_curve,
            percentile_50th_r=p50_curve,
            percentile_75th_r=p75_curve,
            percentile_95th_r=p95_curve,
            final_r_median=final_r_median_val,
            final_r_5th=round(self._percentile(sorted_final_rs, 5), 2),
            final_r_25th=round(self._percentile(sorted_final_rs, 25), 2),
            final_r_75th=round(self._percentile(sorted_final_rs, 75), 2),
            final_r_95th=round(self._percentile(sorted_final_rs, 95), 2),
            max_drawdown_median=max_dd_median_val,
            max_drawdown_95th=round(self._percentile(sorted_max_dds, 95), 2),
            max_drawdown_worst=round(max(sim_max_dds), 2),
            probability_of_ruin_threshold=round((ruin_hit_count / num_sims) * 100, 1),
            probability_of_target_r=round((target_hit_count / num_sims) * 100, 1),
            probability_of_profit=round((profit_paths_count / num_sims) * 100, 1),
            median_return_to_mdd_ratio=median_ret_mdd,
            worst_consecutive_losses_95th=int(self._percentile(sorted_loss_streaks, 95)),
            ruin_threshold_r=ruin_threshold_r,
            target_r=target_r,
            sampling_method=("bootstrap_with_replacement" if sampling_method == "bootstrap" else "shuffle_without_replacement"),
            assumptions=[
                "Observed R-multiples are representative of future trades.",
                "Trade dependence and regime changes are not modeled.",
                "Results are scenario estimates, not broker-level execution forecasts.",
            ],
        )

    def calculate_risk_of_ruin(
        self,
        trades: Sequence[Trade],
        max_drawdown_tolerance_r: float = 20.0,
        risk_per_trade_pct: float = 1.0,
        num_simulations: int = 2000,
        random_seed: Optional[int] = None
    ) -> RiskOfRuinAnalysis:
        """
        Compute formulaic and empirical Risk of Ruin.

        Uses a Brownian drift-diffusion approximation:
            P(Ruin) = exp( -2 * mu_R * U / sigma_R^2 )
        for positive expectancy. Non-positive sample expectancy is classified as
        critical because this finite sample cannot establish inevitable ruin.
        """
        r_list = self._extract_closed_r_multiples(trades)
        if len(r_list) < 5:
            return RiskOfRuinAnalysis(
                max_drawdown_tolerance_r=max_drawdown_tolerance_r,
                risk_per_trade_pct=risk_per_trade_pct,
                risk_level=RuinRiskLevel.INSUFFICIENT_DATA,
                summary_verdict="Insufficient trade sample for risk of ruin calculation (minimum 5 trades required).",
                recommendations=["Accumulate more trading data with recorded stop-losses to evaluate ruin risk."]
            )

        mean_r = statistics.mean(r_list)
        std_r = statistics.stdev(r_list) if len(r_list) > 1 else 0.0
        u_tolerance = max(1.0, max_drawdown_tolerance_r)
        horizon = len(r_list) * 3

        # Empirical simulation
        mc = self.run_monte_carlo(
            trades=trades,
            num_simulations=num_simulations,
            horizon_trades=horizon,
            ruin_threshold_r=u_tolerance,
            random_seed=random_seed
        )
        empirical_prob = mc.probability_of_ruin_threshold / 100.0

        # Formulaic calculation
        if mean_r <= 0 or std_r <= 1e-6:
            formulaic_prob = 1.0
            risk_level = RuinRiskLevel.CRITICAL_RISK
            verdict = (
                "Critical estimated risk: this sample has non-positive expectancy. "
                "That does not prove inevitable ruin; the empirical percentage is a finite-horizon scenario estimate."
            )
            recommendations = [
                "Halt live trading and review strategy edge.",
                "Verify entry criteria and stop-loss placement rules.",
                "Eliminate unauthorized deviation trades."
            ]
        else:
            # Continuous diffusion ruin approximation
            exponent = -2.0 * mean_r * u_tolerance / (std_r ** 2)
            # Avoid overflow in math.exp
            if exponent > 0:
                formulaic_prob = 1.0
            else:
                formulaic_prob = math.exp(exponent)
            
            formulaic_prob = max(0.0, min(1.0, formulaic_prob))

            # Determine composite risk level based on conservative max of empirical and formulaic
            effective_prob = max(formulaic_prob, empirical_prob)
            if effective_prob < 0.01:
                risk_level = RuinRiskLevel.MINIMAL_RISK
                verdict = f"Minimal Risk of Ruin ({effective_prob*100:.1f}%): Edge is robust against {u_tolerance:.0f}R drawdown."
                recommendations = ["Maintain current risk discipline and consistent position sizing."]
            elif effective_prob < 0.05:
                risk_level = RuinRiskLevel.LOW_RISK
                verdict = f"Low Risk of Ruin ({effective_prob*100:.1f}%): Sustainable edge with healthy margin of safety."
                recommendations = ["Continue following strategy rules. Keep max risk per trade <= 1-2%."]
            elif effective_prob < 0.15:
                risk_level = RuinRiskLevel.MODERATE_RISK
                verdict = f"Moderate Risk of Ruin ({effective_prob*100:.1f}%): Elevated probability of hitting {u_tolerance:.0f}R drawdown."
                recommendations = [
                    "Consider reducing risk per trade by 25-50%.",
                    "Audit losing streaks to identify setup flaws."
                ]
            elif effective_prob < 0.35:
                risk_level = RuinRiskLevel.HIGH_RISK
                verdict = f"High Risk of Ruin ({effective_prob*100:.1f}%): Strategy variance poses significant capital risk."
                recommendations = [
                    "Reduce position size to lower volatility.",
                    "Review win rate vs risk-reward ratio."
                ]
            else:
                risk_level = RuinRiskLevel.CRITICAL_RISK
                verdict = f"Critical Risk of Ruin ({effective_prob*100:.1f}%): Strategy parameters create severe risk of drawdown."
                recommendations = [
                    "Strategy requires immediate optimization before scaling.",
                    "Enforce strict stop-losses on all setups."
                ]

        return RiskOfRuinAnalysis(
            empirical_ruin_probability=round(empirical_prob * 100, 1),
            formulaic_ruin_probability=round(formulaic_prob * 100, 1),
            max_drawdown_tolerance_r=u_tolerance,
            risk_per_trade_pct=risk_per_trade_pct,
            risk_level=risk_level,
            summary_verdict=verdict,
            recommendations=recommendations,
            simulation_horizon_trades=horizon,
            assumptions=[
                f"Empirical estimate uses {horizon} trades and bootstrap sampling with replacement.",
                "Formulaic estimate assumes independent, stationary R-multiples and a continuous diffusion approximation.",
                "risk_per_trade_pct is informational because the drawdown threshold is supplied in R; convert an account-percent limit to R before calling.",
                "Past trade history does not model spread, slippage, commissions, clustering, or regime changes unless already reflected in realized R.",
            ]
        )

    def calculate_risk_of_ruin_matrix(
        self,
        trades: Sequence[Trade],
        risk_per_trade_options: Optional[Sequence[float]] = None,
        drawdown_options: Optional[Sequence[float]] = None,
    ) -> RiskOfRuinMatrix:
        """
        Compute multi-scenario Risk of Ruin sensitivity matrix across varying position risk
        allocations and drawdown tolerances.
        """
        risk_opts = list(risk_per_trade_options or [0.5, 1.0, 1.5, 2.0, 3.0])
        dd_opts = list(drawdown_options or [10.0, 20.0, 30.0, 50.0])

        r_list = self._extract_closed_r_multiples(trades)
        if len(r_list) < 5:
            cells = []
            for r_pct in risk_opts:
                for dd_pct in dd_opts:
                    u_tol = round(dd_pct / r_pct, 2)
                    consec = int(dd_pct // r_pct)
                    cells.append(RiskOfRuinMatrixCell(
                        risk_per_trade_pct=r_pct,
                        drawdown_pct=dd_pct,
                        drawdown_tolerance_r=u_tol,
                        consecutive_losses_to_ruin=consec,
                        ruin_probability=0.0,
                        risk_level="INSUFFICIENT_DATA"
                    ))
            return RiskOfRuinMatrix(
                risk_per_trade_options=risk_opts,
                drawdown_options=dd_opts,
                cells=cells,
                optimal_risk_pct=1.0,
                capital_preservation_score=100.0
            )

        mean_r = statistics.mean(r_list)
        std_r = statistics.stdev(r_list) if len(r_list) > 1 else 0.0

        cells: List[RiskOfRuinMatrixCell] = []
        ruin_probs_standard = []

        for r_pct in risk_opts:
            for dd_pct in dd_opts:
                u_tol = round(dd_pct / r_pct, 2)
                consec = int(dd_pct // r_pct)

                if mean_r <= 0 or std_r <= 1e-6:
                    prob = 100.0
                    level = "CRITICAL"
                else:
                    exponent = -2.0 * mean_r * u_tol / (std_r ** 2)
                    exponent = max(-100.0, min(0.0, exponent))
                    val = math.exp(exponent) * 100.0
                    prob = round(max(0.0, min(100.0, val)), 1)

                    if prob < 1.0:
                        level = "SAFE"
                    elif prob < 5.0:
                        level = "LOW"
                    elif prob < 20.0:
                        level = "MODERATE"
                    elif prob < 50.0:
                        level = "ELEVATED"
                    else:
                        level = "CRITICAL"

                cells.append(RiskOfRuinMatrixCell(
                    risk_per_trade_pct=r_pct,
                    drawdown_pct=dd_pct,
                    drawdown_tolerance_r=u_tol,
                    consecutive_losses_to_ruin=consec,
                    ruin_probability=prob,
                    risk_level=level
                ))

                if r_pct in (1.0, 2.0) and dd_pct in (20.0, 30.0):
                    ruin_probs_standard.append(prob)

        safe_risk_candidates = [
            c.risk_per_trade_pct for c in cells
            if c.drawdown_pct == 20.0 and c.ruin_probability <= 1.0
        ]
        if safe_risk_candidates:
            optimal_risk = max(safe_risk_candidates)
        else:
            low_candidates = [
                c.risk_per_trade_pct for c in cells
                if c.drawdown_pct == 20.0 and c.ruin_probability <= 5.0
            ]
            optimal_risk = max(low_candidates) if low_candidates else 0.5

        avg_ruin = statistics.mean(ruin_probs_standard) if ruin_probs_standard else 0.0
        preservation_score = round(max(0.0, min(100.0, 100.0 - avg_ruin)), 1)

        return RiskOfRuinMatrix(
            risk_per_trade_options=risk_opts,
            drawdown_options=dd_opts,
            cells=cells,
            optimal_risk_pct=optimal_risk,
            capital_preservation_score=preservation_score
        )

    def calculate_rolling_metrics(
        self,
        trades: Sequence[Trade],
        window_sizes: Sequence[int] = (20, 50, 100)
    ) -> Dict[int, RollingAnalyticsResult]:
        """
        Calculate rolling sliding window metrics across historical trade sequence.
        """
        closed_trades = [t for t in trades if t.status and t.status.upper() == "CLOSED" and t.realized_r is not None]
        results: Dict[int, RollingAnalyticsResult] = {}

        for w in window_sizes:
            if len(closed_trades) < w:
                results[w] = RollingAnalyticsResult(
                    window_size=w,
                    points=[],
                    edge_stability_verdict="INSUFFICIENT_DATA",
                    stability_score=0.0,
                    current_expectancy_trend="INSUFFICIENT_DATA"
                )
                continue

            points: List[RollingMetricPoint] = []
            expectancies: List[float] = []

            for i in range(w, len(closed_trades) + 1):
                window = closed_trades[i - w : i]
                current_trade = window[-1]

                r_vals = [float(t.realized_r) for t in window if t.realized_r is not None]
                profits = [float(t.profit) for t in window if t.profit is not None]

                win_count = sum(1 for r in r_vals if r > 0)
                loss_count = sum(1 for r in r_vals if r < 0)
                win_rate = (win_count / len(r_vals)) * 100 if r_vals else 0.0

                wins_r = [r for r in r_vals if r > 0]
                losses_r = [r for r in r_vals if r < 0]
                # sum()/len() instead of statistics.mean(): identical result, but mean()'s
                # exact-arithmetic internals made this the dominant cost of this loop
                # (called per-window across ~6.8k window positions - ~20s on a real account).
                avg_win_r = (sum(wins_r) / len(wins_r)) if wins_r else 0.0
                avg_loss_r = abs(sum(losses_r) / len(losses_r)) if losses_r else 0.0

                p_win = win_count / len(r_vals) if r_vals else 0.0
                p_loss = loss_count / len(r_vals) if r_vals else 0.0
                expectancy_r = (p_win * avg_win_r) - (p_loss * avg_loss_r)
                expectancies.append(expectancy_r)

                gross_profit = sum(p for p in profits if p > 0)
                gross_loss = abs(sum(p for p in profits if p < 0))
                profit_factor = (gross_profit / gross_loss) if gross_loss > 0 else (99.9 if gross_profit > 0 else 0.0)

                # Drawdown in window
                cum_r = 0.0
                peak = 0.0
                max_dd = 0.0
                for r in r_vals:
                    cum_r += r
                    if cum_r > peak:
                        peak = cum_r
                    dd = peak - cum_r
                    if dd > max_dd:
                        max_dd = dd

                ticket_id = getattr(current_trade, "position_id", 0) or getattr(current_trade, "id", 0) or 0
                points.append(RollingMetricPoint(
                    trade_index=i,
                    ticket=ticket_id,
                    win_rate=round(win_rate, 1),
                    expectancy_r=round(expectancy_r, 3),
                    profit_factor=round(profit_factor, 2) if profit_factor is not None else None,
                    avg_r=round(sum(r_vals) / len(r_vals), 3) if r_vals else 0.0,
                    max_drawdown_r=round(max_dd, 2)
                ))

            # Evaluate edge stability and trend
            positive_windows = sum(1 for exp in expectancies if exp > 0)
            prop_positive = positive_windows / len(expectancies) if expectancies else 0.0
            
            exp_std = statistics.stdev(expectancies) if len(expectancies) > 1 else 0.0
            exp_mean = statistics.mean(expectancies) if expectancies else 0.0

            # Stability score: reward high proportion of positive windows and low coefficient of variation
            cv = (exp_std / abs(exp_mean)) if abs(exp_mean) > 1e-4 else 2.0
            stability_score = max(0.0, min(1.0, prop_positive * (1.0 / (1.0 + 0.5 * cv))))

            # Trend direction: compare last 20% of windows with first 20%
            if len(expectancies) >= 5:
                k = max(2, len(expectancies) // 5)
                recent_avg = statistics.mean(expectancies[-k:])
                early_avg = statistics.mean(expectancies[:k])
                diff = recent_avg - early_avg
                if diff > 0.15:
                    trend = "IMPROVING"
                elif diff < -0.15:
                    trend = "DECAYING"
                else:
                    trend = "STABLE"
            else:
                trend = "STABLE"

            if prop_positive >= 0.85 and stability_score >= 0.7:
                verdict = "HIGHLY_STABLE_EDGE"
            elif prop_positive >= 0.65:
                verdict = "MODERATE_STABILITY_EDGE"
            elif prop_positive >= 0.40:
                verdict = "INCONSISTENT_VOLATILE_EDGE"
            else:
                verdict = "PERSISTENT_NEGATIVE_EDGE"

            results[w] = RollingAnalyticsResult(
                window_size=w,
                points=points,
                edge_stability_verdict=verdict,
                stability_score=round(stability_score, 2),
                current_expectancy_trend=trend
            )

        return results

    def calculate_bootstrap_confidence_intervals(
        self,
        trades: Sequence[Trade],
        num_resamples: int = 2000,
        confidence_level: float = 0.95,
        random_seed: Optional[int] = None
    ) -> BootstrapConfidenceIntervals:
        """
        Calculate bootstrap confidence intervals for key performance metrics.
        """
        closed_trades = [t for t in trades if t.status and t.status.upper() == "CLOSED" and t.realized_r is not None]
        n_samples = len(closed_trades)
        warnings: List[str] = []

        if n_samples < 5:
            return BootstrapConfidenceIntervals(
                sample_size=n_samples,
                confidence_level=confidence_level,
                is_statistically_significant=False,
                warnings=["Insufficient sample size for bootstrap inference (minimum 5 trades required)."]
            )

        if n_samples < 30:
            warnings.append(f"Small sample size ({n_samples} trades). Results have wide confidence intervals.")
        elif n_samples < 50:
            warnings.append(f"Moderate sample size ({n_samples} trades). 50+ trades recommended for high statistical power.")

        rng = random.Random(random_seed)
        alpha = (1.0 - confidence_level) / 2.0
        lower_p = alpha * 100
        upper_p = (1.0 - alpha) * 100

        resampled_win_rates: List[float] = []
        resampled_expectancies: List[float] = []
        resampled_profit_factors: List[float] = []
        resampled_avg_rs: List[float] = []

        for _ in range(num_resamples):
            resample = rng.choices(closed_trades, k=n_samples)
            r_vals = [float(t.realized_r) for t in resample if t.realized_r is not None]
            profits = [float(t.profit) for t in resample if t.profit is not None]

            # Win Rate
            win_count = sum(1 for r in r_vals if r > 0)
            loss_count = sum(1 for r in r_vals if r < 0)
            wr = (win_count / len(r_vals)) * 100 if r_vals else 0.0
            resampled_win_rates.append(wr)

            # Avg R (sum()/len() instead of statistics.mean(): same result, far less overhead
            # across num_resamples iterations each processing the full n_samples resample)
            avg_r = (sum(r_vals) / len(r_vals)) if r_vals else 0.0
            resampled_avg_rs.append(avg_r)

            # Expectancy
            wins_r = [r for r in r_vals if r > 0]
            losses_r = [r for r in r_vals if r < 0]
            avg_win_r = (sum(wins_r) / len(wins_r)) if wins_r else 0.0
            avg_loss_r = abs(sum(losses_r) / len(losses_r)) if losses_r else 0.0
            p_win = win_count / len(r_vals) if r_vals else 0.0
            p_loss = loss_count / len(r_vals) if r_vals else 0.0
            exp_r = (p_win * avg_win_r) - (p_loss * avg_loss_r)
            resampled_expectancies.append(exp_r)

            # Profit Factor
            gp = sum(p for p in profits if p > 0)
            gl = abs(sum(p for p in profits if p < 0))
            pf = (gp / gl) if gl > 0 else (99.9 if gp > 0 else 0.0)
            resampled_profit_factors.append(pf)

        resampled_win_rates.sort()
        resampled_expectancies.sort()
        resampled_profit_factors.sort()
        resampled_avg_rs.sort()

        win_rate_ci = (
            round(self._percentile(resampled_win_rates, lower_p), 1),
            round(self._percentile(resampled_win_rates, upper_p), 1)
        )
        expectancy_ci = (
            round(self._percentile(resampled_expectancies, lower_p), 3),
            round(self._percentile(resampled_expectancies, upper_p), 3)
        )
        pf_ci = (
            round(self._percentile(resampled_profit_factors, lower_p), 2),
            round(self._percentile(resampled_profit_factors, upper_p), 2)
        )
        avg_r_ci = (
            round(self._percentile(resampled_avg_rs, lower_p), 3),
            round(self._percentile(resampled_avg_rs, upper_p), 3)
        )

        # Statistical significance: 95% lower bound of Expectancy > 0 and sample size >= 20
        is_significant = (expectancy_ci[0] > 0.0) and (n_samples >= 20)
        if not is_significant and expectancy_ci[0] <= 0.0:
            warnings.append("Expectancy 95% CI includes zero or negative values: Trading edge is not yet statistically significant.")

        return BootstrapConfidenceIntervals(
            sample_size=n_samples,
            confidence_level=confidence_level,
            win_rate_ci=win_rate_ci,
            expectancy_ci=expectancy_ci,
            profit_factor_ci=pf_ci,
            avg_r_ci=avg_r_ci,
            is_statistically_significant=is_significant,
            warnings=warnings
        )

    def analyze_quant_research(
        self,
        trades: Sequence[Trade],
        num_simulations: int = 1000,
        horizon_trades: Optional[int] = None,
        ruin_threshold_r: float = 10.0,
        target_r: float = 20.0,
        max_drawdown_tolerance_r: float = 20.0,
        rolling_windows: Sequence[int] = (20, 50, 100),
        random_seed: Optional[int] = None,
        sampling_method: str = "bootstrap"
    ) -> QuantResearchResult:
        """
        Execute full comprehensive quantitative risk research analytics.
        """
        closed_with_r = [t for t in trades if t.status and t.status.upper() == "CLOSED" and t.realized_r is not None]

        mc = self.run_monte_carlo(
            trades=trades,
            num_simulations=num_simulations,
            horizon_trades=horizon_trades,
            ruin_threshold_r=ruin_threshold_r,
            target_r=target_r,
            random_seed=random_seed,
            sampling_method=sampling_method
        )

        ror = self.calculate_risk_of_ruin(
            trades=trades,
            max_drawdown_tolerance_r=max_drawdown_tolerance_r,
            num_simulations=num_simulations,
            random_seed=random_seed
        )

        rolling = self.calculate_rolling_metrics(
            trades=trades,
            window_sizes=rolling_windows
        )

        ci = self.calculate_bootstrap_confidence_intervals(
            trades=trades,
            num_resamples=num_simulations,
            random_seed=random_seed
        )

        ruin_matrix = self.calculate_risk_of_ruin_matrix(trades=trades)

        var_95 = None
        cvar_95 = None
        var_99 = None
        cvar_99 = None
        median_r = None
        p25_r = None
        p75_r = None
        iqr_r = None
        sharpe_r = None
        t_stat_r = None
        p_value_r = None
        sortino_r = None
        calmar_r = None
        kelly_pct = None
        half_kelly_pct = None
        ulcer_index_r = None
        martin_ratio_r = None
        serenity_ratio_r = None
        expectancy_to_cvar_95 = None
        gain_to_pain_ratio = None
        omega_ratio_r = None
        skewness_r = None
        excess_kurtosis_r = None
        tail_ratio_r = None
        k_ratio = None
        equity_r_squared = None
        first_half_expectancy_r = None
        second_half_expectancy_r = None
        edge_shift_r = None
        first_half_win_rate = None
        second_half_win_rate = None

        if closed_with_r:
            r_vals = sorted([float(t.realized_r) for t in closed_with_r])
            var_95 = round(self._percentile(r_vals, 5.0), 3)
            var_99 = round(self._percentile(r_vals, 1.0), 3)
            cvar_95_vals = [r for r in r_vals if r <= var_95]
            cvar_95 = round(sum(cvar_95_vals) / len(cvar_95_vals), 3) if cvar_95_vals else var_95
            cvar_99_vals = [r for r in r_vals if r <= var_99]
            cvar_99 = round(sum(cvar_99_vals) / len(cvar_99_vals), 3) if cvar_99_vals else var_99

            median_r = round(self._percentile(r_vals, 50.0), 3)
            p25_r = round(self._percentile(r_vals, 25.0), 3)
            p75_r = round(self._percentile(r_vals, 75.0), 3)
            iqr_r = round(p75_r - p25_r, 3)

            # Tail Ratio: 95th percentile gain / absolute 5th percentile loss
            p95_r = self._percentile(r_vals, 95.0)
            if var_95 < -1e-9:
                tail_ratio_r = round(max(p95_r, 0.0) / abs(var_95), 3)

            r_vals_chron = [float(t.realized_r) for t in closed_with_r]
            mean_r = sum(r_vals_chron) / len(r_vals_chron)

            # Sharpe Ratio (R-multiple based) & Statistical Significance (t-stat / p-value)
            if len(r_vals_chron) >= 2:
                std_r = statistics.stdev(r_vals_chron)
                if std_r > 1e-6:
                    sharpe_r = round(mean_r / std_r, 3)
                    t_stat_r = round((mean_r / std_r) * math.sqrt(len(r_vals_chron)), 3)
                    p_value_r = round(math.erfc(abs(t_stat_r) / math.sqrt(2.0)), 4)
                else:
                    sharpe_r = 0.0
            else:
                sharpe_r = 0.0

            # Sortino Ratio (R-multiple downside risk deviation)
            neg_r = [r for r in r_vals_chron if r < 0]
            if neg_r:
                downside_dev = math.sqrt(sum(r ** 2 for r in neg_r) / len(r_vals_chron))
                sortino_r = round(mean_r / downside_dev, 3) if downside_dev > 1e-6 else 0.0
            else:
                sortino_r = 99.9 if mean_r > 0 else 0.0

            # Calmar Ratio (Net R / Historical Max Drawdown R) & Ulcer Index (RMS drawdown stress)
            cum_r = 0.0
            peak_r = 0.0
            hist_mdd_r = 0.0
            drawdowns_r: List[float] = []
            for r in r_vals_chron:
                cum_r += r
                if cum_r > peak_r:
                    peak_r = cum_r
                dd = peak_r - cum_r
                drawdowns_r.append(dd)
                if dd > hist_mdd_r:
                    hist_mdd_r = dd
            net_r = sum(r_vals_chron)
            if hist_mdd_r > 1e-4:
                calmar_r = round(net_r / hist_mdd_r, 3)
            else:
                calmar_r = round(net_r, 3) if net_r > 0 else 0.0

            if drawdowns_r:
                mean_sq_dd = sum(d ** 2 for d in drawdowns_r) / len(drawdowns_r)
                ulcer_index_r = round(math.sqrt(mean_sq_dd), 3)
                if ulcer_index_r > 1e-4:
                    martin_ratio_r = round(net_r / ulcer_index_r, 3)
                else:
                    martin_ratio_r = round(net_r, 3) if net_r > 0 else 0.0

            if cvar_95 is not None and cvar_95 < -1e-4:
                expectancy_to_cvar_95 = round(mean_r / abs(cvar_95), 3)
                if ulcer_index_r is not None and ulcer_index_r > 1e-4:
                    serenity_ratio_r = round(net_r / (ulcer_index_r * abs(cvar_95)), 3)

            # Jack Schwager Gain-to-Pain Ratio (Net Profit / Total Absolute Losses)
            losses_monetary = sum(abs(t.profit) for t in closed_with_r if t.profit and t.profit < 0)
            net_profit_monetary = sum(t.profit for t in closed_with_r if t.profit is not None)
            losses_r = sum(abs(r) for r in neg_r)
            if losses_monetary > 1e-4:
                gain_to_pain_ratio = round(net_profit_monetary / losses_monetary, 2)
            elif losses_r > 1e-4:
                gain_to_pain_ratio = round(net_r / losses_r, 2)
            else:
                gain_to_pain_ratio = 99.9 if (net_profit_monetary > 0 or net_r > 0) else 0.0

            # Omega Ratio (threshold 0R): sum of gains / sum of absolute losses
            gains_r_total = sum(r for r in r_vals_chron if r > 0)
            if losses_r > 1e-9:
                omega_ratio_r = round(gains_r_total / losses_r, 3)

            # Distribution shape: skewness and excess kurtosis (population moments)
            n_r = len(r_vals_chron)
            if n_r >= 3:
                m2 = sum((r - mean_r) ** 2 for r in r_vals_chron) / n_r
                if m2 > 1e-12:
                    m3 = sum((r - mean_r) ** 3 for r in r_vals_chron) / n_r
                    skewness_r = round(m3 / (m2 ** 1.5), 3)
                    if n_r >= 4:
                        m4 = sum((r - mean_r) ** 4 for r in r_vals_chron) / n_r
                        excess_kurtosis_r = round(m4 / (m2 ** 2) - 3.0, 3)

            # Equity Curve Consistency: K-Ratio & R^2 Linearity
            if n_r >= 5:
                cum_r_curve: List[float] = []
                running_r = 0.0
                for r in r_vals_chron:
                    running_r += r
                    cum_r_curve.append(running_r)
                x_mean = (n_r + 1) / 2.0
                y_mean = sum(cum_r_curve) / n_r
                s_xx = sum((i - x_mean) ** 2 for i in range(1, n_r + 1))
                s_xy = sum((i - x_mean) * (y - y_mean) for i, y in enumerate(cum_r_curve, start=1))
                s_yy = sum((y - y_mean) ** 2 for y in cum_r_curve)
                if s_xx > 1e-12:
                    slope = s_xy / s_xx
                    intercept = y_mean - slope * x_mean
                    ssr = sum((y - (intercept + slope * i)) ** 2 for i, y in enumerate(cum_r_curve, start=1))
                    equity_r_squared = (
                        round(max(0.0, min(1.0, 1.0 - (ssr / s_yy))), 3)
                        if s_yy > 1e-12 else 0.0
                    )
                    se_slope = math.sqrt((ssr / (n_r - 2)) / s_xx) if n_r > 2 else 0.0
                    if se_slope > 1e-12:
                        k_ratio = round(slope / (se_slope * math.sqrt(n_r)), 3)

            # Half-Split Edge Stability (First Half vs Second Half of History)
            if n_r >= 10:
                mid_idx = n_r // 2
                first_half = r_vals_chron[:mid_idx]
                second_half = r_vals_chron[mid_idx:]
                first_half_expectancy_r = round(sum(first_half) / len(first_half), 3)
                second_half_expectancy_r = round(sum(second_half) / len(second_half), 3)
                edge_shift_r = round(second_half_expectancy_r - first_half_expectancy_r, 3)
                first_half_win_rate = round(sum(1 for r in first_half if r > 0) / len(first_half) * 100.0, 1)
                second_half_win_rate = round(sum(1 for r in second_half if r > 0) / len(second_half) * 100.0, 1)

            # Kelly Criterion & Half-Kelly
            pos_r = [r for r in r_vals_chron if r > 0]
            if pos_r and neg_r:
                p_win = len(pos_r) / len(r_vals_chron)
                avg_win = sum(pos_r) / len(pos_r)
                avg_loss = abs(sum(neg_r) / len(neg_r))
                payoff_b = avg_win / avg_loss if avg_loss > 1e-6 else 0.0
                if payoff_b > 0:
                    k = (p_win * (payoff_b + 1.0) - 1.0) / payoff_b
                    kelly_pct = round(max(0.0, k) * 100.0, 1)
                    half_kelly_pct = round(kelly_pct / 2.0, 1)
                else:
                    kelly_pct = 0.0
                    half_kelly_pct = 0.0
            elif pos_r and not neg_r:
                kelly_pct = 100.0
                half_kelly_pct = 50.0
            else:
                kelly_pct = 0.0
                half_kelly_pct = 0.0

        return QuantResearchResult(
            monte_carlo=mc,
            risk_of_ruin=ror,
            rolling_analytics=rolling,
            confidence_intervals=ci,
            total_trades_analyzed=len(trades),
            trades_with_r_count=len(closed_with_r),
            var_95_r=var_95,
            cvar_95_r=cvar_95,
            var_99_r=var_99,
            cvar_99_r=cvar_99,
            median_r=median_r,
            p25_r=p25_r,
            p75_r=p75_r,
            iqr_r=iqr_r,
            sharpe_ratio_r=sharpe_r,
            t_stat_r=t_stat_r,
            p_value_r=p_value_r,
            sortino_ratio_r=sortino_r,
            calmar_ratio_r=calmar_r,
            kelly_criterion_pct=kelly_pct,
            half_kelly_pct=half_kelly_pct,
            ulcer_index_r=ulcer_index_r,
            martin_ratio_r=martin_ratio_r,
            serenity_ratio_r=serenity_ratio_r,
            expectancy_to_cvar_95=expectancy_to_cvar_95,
            gain_to_pain_ratio=gain_to_pain_ratio,
            omega_ratio_r=omega_ratio_r,
            skewness_r=skewness_r,
            excess_kurtosis_r=excess_kurtosis_r,
            tail_ratio_r=tail_ratio_r,
            k_ratio=k_ratio,
            equity_r_squared=equity_r_squared,
            first_half_expectancy_r=first_half_expectancy_r,
            second_half_expectancy_r=second_half_expectancy_r,
            edge_shift_r=edge_shift_r,
            first_half_win_rate=first_half_win_rate,
            second_half_win_rate=second_half_win_rate,
            ruin_matrix=ruin_matrix
        )

    @staticmethod
    def _percentile(sorted_values: List[float], percentile: float) -> float:
        """Calculate percentile from a pre-sorted list of floats."""
        if not sorted_values:
            return 0.0
        if len(sorted_values) == 1:
            return sorted_values[0]
        p = max(0.0, min(100.0, percentile))
        idx = (p / 100.0) * (len(sorted_values) - 1)
        lower = int(math.floor(idx))
        upper = int(math.ceil(idx))
        if lower == upper:
            return sorted_values[lower]
        weight = idx - lower
        return sorted_values[lower] * (1.0 - weight) + sorted_values[upper] * weight
