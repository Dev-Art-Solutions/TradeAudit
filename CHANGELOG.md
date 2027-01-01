# Changelog

## Unreleased

### Added

- Monte Carlo 25th–75th Interquartile Outcome Band (`final_r_25th`, `final_r_75th`) in `QuantResearchAnalyzer`, the Stress Testing & Risk of Ruin card (`#quant`), and generated Audit Reports (`_build_quant_section`), highlighting the realistic 50% probability range at the end of the simulated horizon.


- Best Winning Streak Gain (`best_winning_streak_profit`, `best_winning_streak_r`) in `PerformanceAnalyzer`, the Dashboard `Streaks & Extremes` card, and generated Audit Reports (`_build_core_metrics_table`), pairing peak winning streak magnitude directly against worst losing streak cost.


- Rule-by-Rule Strategy Violation Breakdown (`by_violation_rule`) in `BreakdownAnalyzer`, `#breakdowns` (under Rule Compliance), and generated Audit Reports (`_build_breakdown_sections`), quantifying the exact P&L, Win Rate, and Expectancy impact of each individual violated rule (`MAX_RISK_PERCENT`, `MIN_RR`, `SL_REQUIRED`, `MAX_TRADES_PER_DAY`, etc.).


- Lot Size / Volume Tier Breakdown (`by_volume_tier`) in `BreakdownAnalyzer`, `#breakdowns` (under Symbol & Direction), and generated Audit Reports (`_build_breakdown_sections`), categorizing trades across Micro (<= 0.05 lots), Mini (0.05-0.25 lots), Standard (0.25-1.00 lots), and Heavy (> 1.00 lots) tiers.


- Compliant vs. Deviation Expectancy Gap (`compliant_vs_deviation_expectancy_gap_r`) and Unassigned Trades Count (`unassigned_trades_count`) in `StrategyTraderComparator`, the Strategy vs. Trader hero strip (`#strategy-vs-trader`), and generated Audit Reports (`_build_strategy_trader_section`), quantifying the per-trade R advantage of following strategy rules over discretionary deviations.


- Win Rate Margin of Safety / Breakeven Cushion (`win_rate_cushion_pct`) in `PerformanceAnalyzer`, the Dashboard `Win Rate` KPI card, and generated Audit Reports (`_build_core_metrics_table`), quantifying the percentage-point buffer above or below mathematical breakeven win rate.


- Current Drawdown & Active Streak State (`current_drawdown_r`, `current_drawdown_monetary`, `current_streak_count`, `is_at_equity_high`) in `PerformanceAnalyzer`, the Dashboard `Max Drawdown` card, and generated Audit Reports (`_build_core_metrics_table`), showing live drawdown distance from peak and active winning/losing streak at a glance.


- Automated Behavior Flag Breakdown (`by_behavior_flag`) in `BreakdownAnalyzer`, `#breakdowns` (under Psychology & Emotion), and generated Audit Reports (`_build_breakdown_sections`), plus a `Max DD (R)` column across all multi-dimensional breakdown tables in the web UI.


- R-Multiple Extremes & Dispersion (`best_trade_r`, `worst_trade_r`, `stdev_r`) in `PerformanceAnalyzer`, the Dashboard `Expectancy (R)` KPI card, and generated Audit Reports (`_build_core_metrics_table`), exposing single-trade R range and per-trade R standard deviation across the portfolio and every breakdown dimension.


- Monte Carlo Probability of Profit (`probability_of_profit`) and Median Return-to-Max-Drawdown Ratio (`median_return_to_mdd_ratio`) in `QuantResearchAnalyzer`, the Stress Testing & Risk of Ruin card (`#quant`), and generated Audit Reports (`_build_quant_section`).


- Daily Trade Frequency & Peak Day Execution metrics (`avg_trades_per_day`, `max_trades_in_single_day`) in `PerformanceAnalyzer`, the Dashboard `Streaks & Extremes` card, and generated Audit Reports (`_build_core_metrics_table`), highlighting overtrading intensity and single-day execution spikes.


- Non-parametric R-multiple center & spread metrics (`median_r`, `p25_r`, `p75_r`, `iqr_r`) in `QuantResearchAnalyzer`, the Quant & Risk ratios card (`#quant`), and generated Audit Reports (`_build_quant_section`), exposing typical trade outcomes and interquartile range unaffected by extreme outliers.


- Top-3 Trades Profit Concentration (`top_3_trades_profit_share`, `net_profit_ex_top_3`) in `PerformanceAnalyzer`, the Dashboard `Streaks & Extremes` card, and generated Audit Reports (`_build_core_metrics_table`), checking whether portfolio profitability relies heavily on the top three outlier winners.


- Statistical Significance hypothesis testing (`t_stat_r`, `p_value_r`) in `QuantResearchAnalyzer`, the Quant & Risk `Sharpe Ratio (R)` card (`#quant`), and generated Audit Reports (`_build_quant_section`), testing whether the observed mean R-multiple edge is statistically distinguishable from random noise (`p < 0.05`).


- Serenity Ratio (`serenity_ratio_r`) and Expectancy-to-Tail-Risk (`expectancy_to_cvar_95`) in `QuantResearchAnalyzer`, the Quant & Risk ratios card (`#quant`), and generated Audit Reports (`_build_quant_section`), combining drawdown path stress (Ulcer Index) and 95% Expected Shortfall (CVaR) into composite tail-risk efficiency ratios.


- Winner vs. Loser Holding Duration & Disposition Effect Ratio (`avg_winner_duration_minutes`, `avg_loser_duration_minutes`, `duration_asymmetry_ratio`) in `PerformanceAnalyzer`, the Dashboard `Recovery & Calmar` card, and the generated Audit Report core KPI table, exposing whether winners are held longer than losers (`>= 1.0x`) or cut early.


- Time Underwater Percentage (`underwater_pct`) and Equity Highs Count (`equity_highs_count`) in `PerformanceAnalyzer`, the Dashboard `Max Drawdown` card, and the generated Audit Report core KPI table, quantifying what share of closed trades were spent below peak equity versus setting new equity highs.


- Planned R:R Setup Quality Breakdown (`by_planned_rr_tier`) in `BreakdownAnalyzer`, the Breakdowns view (`#breakdowns` under Strategies), and generated Audit Reports (`_build_breakdown_sections`), grouping trades across Low (< 1.5:1), Balanced (1.5-2.5:1), High (2.5-4.0:1), Asymmetric (> 4.0:1), and No Target R:R tiers.


- Half-Split Edge Stability & Decay diagnostics (`first_half_expectancy_r`, `second_half_expectancy_r`, `edge_shift_r`, `first_half_win_rate`, `second_half_win_rate`) in `QuantResearchAnalyzer`, the Quant & Risk ratios card (`#quant`), and generated Audit Reports (`_build_quant_section`), comparing the first half vs. second half of trade history to detect edge decay or regime improvement.


- Position Risk Sizing Tier Breakdown (`by_risk_tier`) in `BreakdownAnalyzer`, the Breakdowns view (`#breakdowns` under Rule Compliance), and generated Audit Reports (`_build_breakdown_sections`), categorizing trades across Low Risk (<= 0.5%), Standard Risk (0.5%-1.25%), Elevated Risk (1.25%-2.5%), Overleveraged (> 2.5%), and Unknown Risk to expose size-induced edge degradation.


- Calendar Month Breakdown (`by_month`, `YYYY-MM`) in `BreakdownAnalyzer`, the Breakdowns view (`#breakdowns` under Time & Sessions), and generated Audit Reports (`_build_breakdown_sections`), providing month-by-month win rate, net P/L, net R, expectancy, and profit factor tracking.


- Calm vs. Emotional Mindset Cohort analytics (`calm_performance`, `emotional_trade_rate`, `calm_vs_emotional_expectancy_gap_r`) in `StrategyTraderComparator`, the Strategy vs. Trader Execution Cohort Deep-Dive (`#strategy-vs-trader`), and generated Audit Reports (`_build_strategy_trader_section`), quantifying the exact R-expectancy gap between calm and emotionally flagged executions.


- Best / Worst Trading Day P&L & Average Daily P&L (`best_day_profit`, `worst_day_loss`, `avg_daily_pnl`) in `PerformanceAnalyzer`, the Dashboard `Streaks & Extremes` card, and the generated Audit Report core KPI table, complementing Prop Firm daily consistency checks with daily loss limit visibility.


- Stop-Loss Protection & Oversized Loss Tail Breach metrics (`sl_protection_rate`, `unprotected_trades_count`, `oversized_losses_count`, `oversized_losses_cost`) in `PerformanceAnalyzer`, the Dashboard `Max Drawdown` card, and the generated Audit Report core KPI table, exposing naked/unprotected positions and losses that exceed -1.25R planned risk.


- Stop-Loss Protection & Oversized Loss Tail Breach metrics (`sl_protection_rate`, `unprotected_trades_count`, `oversized_losses_count`, `oversized_losses_cost`) in `PerformanceAnalyzer`, the Dashboard `Max Drawdown` card, and the generated Audit Report core KPI table, exposing naked/unprotected positions and losses that exceed -1.25R planned risk.


- Stop-Loss Protection & Loss Tail Discipline metrics (`sl_protection_rate`, `unprotected_trades_count`, `oversized_losses_count`, `oversized_losses_cost`) in `PerformanceAnalyzer`, the Dashboard `Max Drawdown` card, and the generated Audit Report core KPI table, exposing unprotected trades and losses exceeding `-1.25R`.


- Daily Consistency & Prop Firm Profit Concentration metrics (`trading_days_count`, `profitable_days_pct`, `best_day_profit_share`) in `PerformanceAnalyzer`, the Dashboard `Streaks & Extremes` card, and the generated Audit Report core KPI table, tracking active trading days, green-day win rate, and single-day profit concentration against prop firm consistency rules.


- Lars Kestner K-Ratio (`k_ratio`) and Equity Curve Linearity (`equity_r_squared`) in `QuantResearchAnalyzer`, the Quant & Risk ratios card (`#quant`), and the generated Audit Report quant table, quantifying how smoothly and consistently the cumulative R equity curve compounds over time.


- Planned R:R & Winner Target Capture Efficiency (`avg_planned_rr`, `winner_rr_capture_pct`, `trades_with_planned_rr`) in `PerformanceAnalyzer`, the Dashboard `Avg Win / Loss & Payout` card, and the generated Audit Report core KPI table, measuring whether winning trades capture their full planned Take-Profit targets or are closed early.

- Execution Cost & Fee Drag analytics (`total_commission`, `total_swap`, `total_fees`, `total_execution_costs`, `cost_drag_pct`) in `PerformanceAnalyzer`, the Dashboard `Net Profit` KPI card, and the generated Audit Report core KPI table, quantifying how much gross winning profit is consumed by broker commissions, swaps, and fees.

- Outlier dependence diagnostics (`best_trade_profit_share` and `net_profit_ex_best`) in `PerformanceAnalyzer`, the Dashboard "Streaks & Extremes" card, and the generated Audit Report core KPI table, showing what share of gross profit comes from the single best trade and what net profit remains without it.

- Worst Losing Streak Cost (`worst_losing_streak_loss` and `worst_losing_streak_r`) in `PerformanceAnalyzer` and the generated Audit Report core KPI table, measuring the largest cumulative monetary and R loss across a single consecutive losing streak (which is not always the longest streak).

- Tail Ratio (`tail_ratio_r`, 95th percentile gain / absolute 5th percentile loss) in `QuantResearchAnalyzer`, the Quant & Risk distribution-shape row (`#quant`), and the generated Audit Report quant table, showing whether the right tail of winners outweighs the left tail of losers.

- Omega Ratio (`omega_ratio_r`), Skewness (`skewness_r`) and Excess Kurtosis (`excess_kurtosis_r`) of R-multiples in `QuantResearchAnalyzer`, a new distribution-shape row in the Quant & Risk ratios card (`#quant`), and the generated Audit Report quant table, exposing gain/loss asymmetry and fat-tail risk that Sharpe-style ratios hide.

- Calmar Ratio (`calmar_ratio`) and Jack Schwager Gain-to-Pain Ratio (`gain_to_pain_ratio`) in `PerformanceMetrics`, Dashboard `Recovery & Calmar` KPI card, and generated Audit Reports (`_build_core_metrics_table`), quantifying R-multiple drawdown recovery and gross loss recovery multiples across all high-level and dimensional breakdowns.

- Peter Martin Ulcer Index (`ulcer_index_r`), Martin Ratio / Ulcer Performance Index (`martin_ratio_r`), and Jack Schwager Gain-to-Pain Ratio (`gain_to_pain_ratio`) in `QuantResearchAnalyzer`, Institutional Risk-Adjusted Ratios & Kelly Allocation card (`#quant`), and generated Audit Reports (`_build_quant_section`), quantifying downside drawdown path stress, recovery efficiency per unit of drawdown ulcer, and gross loss recovery multiples.

- Payoff Ratio (`payoff_ratio`) and Mathematical Breakeven Win Rate (`breakeven_win_rate`) metrics in `PerformanceAnalyzer`, displayed on the Dashboard Win Rate KPI card (`BE: X%`), as a `Payoff (R:R)` column across all multi-dimensional Breakdowns tables, and in generated Audit Report executive summaries.

- Avoidable Bad Loss Drag Percentage (`bad_loss_drag_pct`) and Overall Process Adherence Rate (`rule_adherence_rate`) metrics in `StrategyTraderComparator`, Strategy vs. Trader execution view (`#strategy-vs-trader`), and Four-Quadrant report generation (`_build_four_quadrant_section`), quantifying the exact percentage of gross loss capital wasted on unforced rule deviations.

- Multi-dimensional Strategy Compliance Status Breakdown (`by_compliance`) in `BreakdownAnalyzer`, Breakdowns View (`#breakdowns`), and generated Audit Reports (`_build_breakdown_sections`), analyzing performance differences (win rate, net profit, R expectancy, profit factor) between Fully Compliant, Deviation / Rule Violations, Partial Compliance, and Unchecked trades, along with dedicated navigation category filtering and a Compliant Discipline insight card.

- System Quality Number (Van Tharp SQN) institutional edge diagnostic metric computing sample-normalized expectancies (\( \sqrt{N} \cdot \frac{\text{Mean } R}{\text{StdDev } R} \)) across trading history, classified into standard rating tiers (Poor, Average, Good, Excellent, Superb, Holy Grail), with real-time display in the Dashboard Profit Factor KPI card and inclusion in generated Markdown and HTML audit dossiers.

- Drawdown Duration Horizon analytics (`max_drawdown_duration_trades` and `max_drawdown_duration_days`) in `PerformanceAnalyzer` and Dashboard KPI cards tracking the maximum number of consecutive trades and calendar days spent underwater before setting a new equity high.

- Multi-format Filtered Trade History Export (CSV & JSON) supporting active client and server-side filtration by Symbol, Direction, Outcome, Strategy, and Compliance status with enriched trade metadata including holding duration, net profit, fees, and strategy naming.

- Quantitative Risk Research & Capital Preservation section (Sharpe, Sortino, Calmar, VaR 95%, CVaR 95%, Kelly Criterion, and Risk of Ruin Sensitivity Matrix) integrated directly into generated Markdown audit reports and HTML dossiers.
- Holding Duration Horizon (`by_duration`) and Strategy Assignment (`by_strategy`) breakdown tables integrated into Markdown and HTML export reports.

- Multi-tier Holding Duration Breakdown dimension (`by_duration`) in `BreakdownAnalyzer` and Breakdowns view (`#breakdowns`) categorizing trades across Scalp (< 5m), Intraday (5m-1h, 1h-4h), Session (4h-24h), and Swing (> 24h) horizons with dedicated category filtering, win rates, expectancies, and an Optimal Holding Time hero insight card.

- Risk of Ruin Sensitivity Matrix & Capital Preservation Table (`#quant-ror-matrix-card`) in Quant & Risk (`#quant`) simulating Brownian continuous diffusion ruin probabilities across varying position risk allocations (0.5% to 3.0%) and drawdown limits (10% to 50%), featuring consecutive loss buffers, Capital Preservation Resilience Score (`#quant-resilience-badge`), and optimal risk allocation recommendations.
- Trade Lifecycle Exit Quality classification and 1-Click Markdown Trade Card export (`#drawer-btn-copy-card`) in the Trade Inspection Drawer, providing full target capture, early exit, standard stop, and wide deviation feedback with instant clipboard copy for journaling.

- Real-Time Risk Exposure & Margin Safety Hub (`#lj-risk-hub`) in Live Journal (`#live-journal`) computing aggregate Downside Risk at hard Stop-Loss (in price points), aggregate Upside Target Potential at Take-Profit, portfolio-wide Planned Reward:Risk ratio, and Net Market Directional Bias (Long vs Short volume weighting).
- Open Exposure & Instrument Concentration Radar (`#lj-allocation-card`) in Live Journal aggregating active positions by instrument with volume distribution percentage progress bars, net lots direction badges, floating P/L, and Stop-Loss safety protection indicators.
- Individual position Risk and Planned R:R metrics column in the Live Journal MT5 positions ledger showing point distance to SL/TP and setup R:R skew with uncapped risk alerts on missing Stop-Losses.
- One-click Live Portfolio Snapshot clipboard export button (`#btn-copy-live-summary`) generating structured markdown summaries of open orders, floating P/L, exposure volume, and protection status with interactive toast feedback.
- One-click Quick Preset Filter Pills (`#trades-quick-filters`) on the Trades ledger (`#trades`) enabling instant 1-click triage for All Trades, Winners 🟢, Losers 🔴, Rule Violations ⚠️, Compliant 🎯, and Emotional/Tilt Trades ⚡ with automatic dropdown synchronization.
- Backend live positions summary metadata in `GET /api/live-journal/positions` returning real-time count, total profit, swap, volume, and unprotected order metrics.

- Multi-dimensional Strategy Breakdown dimension (`by_strategy`) in `BreakdownAnalyzer` and Breakdowns view (`#breakdowns`) computing complete performance metrics per strategy and unassigned positions, accompanied by a Top Strategy Edge hero insight card and category filter toggle.
- Trade Setup Pattern tagging and 5-Star Execution Quality Rating review (`#drawer-setup-input`, `#drawer-rating-select`) in the Trade Inspection Drawer with seamless saving to trade journal records and integration into external AI audit prompt generation.
- Institutional Risk-Adjusted Performance Ratios suite in Quant & Risk (`#quant`) computing R-multiple Sharpe Ratio, downside-volatility Sortino Ratio, Calmar Ratio (Net R / Max Drawdown R), and mathematical Kelly Criterion / Half-Kelly optimal capital allocation.
- Interactive Rolling Window Edge & Expectancy Progression Canvas (`#rolling-edge-canvas`) plotting sliding window expectancy evolution across trade history with zero baseline, positive/negative shaded bands, crosshair tooltips, and 20/50/100 trade window switcher.
- Global Trading Sessions Performance Matrix and live market clock hub in the Breakdowns view (`#breakdowns`) covering Asia, London, New York, London/NY Overlap, and Off-Hours sessions with real-time active indicators, win rates, net P/L, expectancy R, and 1-click drill-down filtering to the trades ledger.
- Single-trade AI Audit Prompt generator button (`#drawer-btn-copy-ai-prompt`) in the Trade Inspection Drawer, synthesizing structured MT5 order data, lifecycle SL modifications, rule compliance, and emotion tags for instant external LLM analysis.
- Trade holding duration formatting and planned vs. realized R:R capture efficiency indicators in the Trade Inspection Drawer execution section.
- What-If "Discipline Edge" cumulative equity curves in Strategy vs Trader (`#svt-equity-canvas`) contrasting Actual Realized trajectory against Compliant Rule-Strict and No-Bad-Losses counterfactuals.
- Discipline Alpha quantification measuring the recoverable net R and monetary gain achievable by eliminating Quadrant IV unforced errors.
- Time-series trajectory generation in `StrategyTraderComparator` tracking actual, compliant, and no-bad-losses cumulative R curves step-by-step.
- Interactive crosshair tooltips on the What-If equity curves showing trade-by-trade R comparisons on hover.
- Interactive period, symbol, and strategy filtering toolbar on the Dashboard with quick preset pills (All Time, This Month, Last Month, This Week, Today) and live trade volume counters.
- Advanced risk, payout, and directional breakdown metrics on the Dashboard: Win/Loss monetary payout ratio, largest winning trade, largest losing trade, and Long vs. Short execution win rates.
- Multi-dimensional query parameter support in `GET /api/dashboard` (`period`, `symbol`, `strategy_id`, `custom_start`, `custom_end`) backed by `AnalysisFilter` and `FilterEvaluator`.
- One-click "Today" / current month calendar jump button (`#cal-btn-today`) and dynamic month synchronization in the interactive Trading Calendar.
- Interactive Monte Carlo scenario stress-testing control bar in Quant & Risk supporting customizable horizon, ruin/DD threshold, profit target goal, and sampling methodology (Bootstrap vs. Shuffle).
- One-click scenario presets: Prop Firm Evaluation (10R DD / 10R Target), Conservative Risk Preservation (5R DD / 15R Target), and Aggressive Growth (15R DD / 30R Target).
- Institutional tail risk analytics suite computing historical non-parametric Value at Risk (95% & 99% VaR) and Expected Shortfall (95% & 99% CVaR).
- Parameterized `/api/quant` endpoint with validation constraints and multi-scenario caching.
- Batch trade editing suite in the Trades ledger with multi-selection checkboxes, select-all toggle, and floating bulk action toolbar.
- Bulk strategy assignment and automatic compliance re-evaluation endpoint (`POST /api/trades/bulk-update`) processing batch updates in a single atomic transaction.
- Bulk emotion tagging and unassignment controls allowing traders to rapidly journal multiple trades simultaneously.
- AI Report Persona selection in the audit dossier generator with three specialized evaluation frameworks: Quant & Risk Officer (`quant`), Prop Firm Auditor (`prop_firm`), and Psychology Coach (`psychology`).
- Standalone HTML dossier export (`GET /api/report/export-html`) with embedded dark theme styles, formatted tables, metric cards, and `@media print` layout.
- Native browser print and PDF export button in AI Reports providing zero-dependency clean document printing without sidebars or toolbars.

- Audit Data Quality scoring across risk, stop-loss, strategy-compliance, timing, and trader-review evidence.
- Prioritized dashboard recommendations for incomplete datasets.
- Unit and browser regression coverage for the new quality contract and visualization.
- Privacy-safe runtime diagnostics covering database, storage, disk, backups, and the MT5 adapter.
- An in-app operational readiness panel and downloadable diagnostics snapshot for support workflows.
- Versioned audit evidence snapshots with deterministic SHA-256 dataset fingerprints and no account identifiers.
- Verifiable dataset fingerprint and audit data quality scoring embedded into generated Markdown reports.
- One-click copy interaction and visual indicator for the audit evidence SHA-256 fingerprint on the dashboard.
- Automatic pre-sync SQLite safety snapshots with 24-hour throttling, ten-backup retention, and fail-closed synchronization.
- Backup inventory listing endpoint with live metadata and size tracking in settings.
- Robust Path serialization support in API serialization utilities.
- Configurable report depth selection (Summary, Standard, Full with trade ledger) and direct Markdown file download in the AI Reports tab.
- Trade chart screenshot serving endpoint (`GET /api/screenshots/{filename}`) with token query validation, strict path traversal safeguards, and PNG verification.
- Trade journal screenshot detachment workflow and secure deletion endpoint (`DELETE /api/trades/{trade_id}/screenshots/{filename}`).
- Interactive screenshot gallery, thumbnail cards, and full-resolution lightbox modal preview in the Trade Chart journal.
- Interactive HTML rendering and view mode toggle (Formatted View vs. Raw Markdown) for AI audit reports.
- One-click "Copy AI Prompt" button extracting tailored system prompts and targeted questions for ChatGPT and Claude.
- Scoped report filtering by trading period, symbol, and configurable privacy/anonymization toggles in the AI Reports tab.
- Monte Carlo equity simulation envelope cone chart displaying 5th, 25th, 50th median, 75th, and 95th percentiles with high-DPI canvas rendering.
- Bootstrap 95% Confidence Intervals display exposing empirical win rate, expectancy, profit factor, and average R bounds alongside statistical significance indicators.
- Tail risk stress testing metrics covering 95th-percentile consecutive loss streaks, max drawdown, and target achievement probability in Quant & Risk.
- Unit and browser E2E test coverage for `/api/quant` calculations, Monte Carlo visualizations, and confidence interval metrics.
- Multi-dimensional breakdown analytics suite exposing all 8 dimensions: Symbol, Direction, Session, Weekday, Hourly, Contextual Sequence (Post-Win vs Post-Loss), Streaks, and Emotion.
- Hourly distribution visual bar chart plotting net P/L and trade frequency across the 24-hour UTC cycle.
- Key breakdown insights hero strip highlighting top instrument, optimal session, peak weekday, and post-loss revenge drag indicators.
- Category navigation filter and visual win rate mini progress bars across breakdown tables.
- Unit and browser E2E test coverage for `/api/breakdown` multi-dimensional calculations and interactive views.
- Interactive Four-Quadrant Execution Matrix in "Strategy vs Trader" contrasting Process Adherence (Rules Followed vs Broken) against Market Outcome (Profit vs Loss) with Good Wins, Good Losses, Bad Wins, and Bad Losses cards.
- Interactive 2D Discipline Scatter Plot canvas displaying trades in the Realized R vs Process Adherence plane with quadrant zones, zero baseline crosshairs, and hover tooltips.
- Hero discipline strip with adherence score progress bar, deviation capital leak quantification (in R and monetary), bad losses drag, and quality diagnosis verdicts.
- Execution cohort deep-dive comparison cards contrasting Compliant (Strategy Edge), Deviation (Discipline Leaks), and Emotional (Psychological Drag) trades.
- 1-click quadrant filter navigation enabling instant drill-down from matrix cells to filtered trades in the ledger.
- Unit and Playwright browser E2E test coverage for `/api/strategy-vs-trader` endpoint metrics, matrix rendering, and drill-down interactions.
- Real-time Portfolio & Exposure hero strip in Live Journal tracking open position count, net floating P/L, lot exposure (long vs short), and Stop-Loss safety alerts.
- Live position monitoring table with dynamic SL protection badges, pip distance metrics, take-profit levels, and financing fees.
- Configurable auto-refresh interval selector (Manual, 5s, 10s, 30s) with active polling timer lifecycle management and pulsing beacon indicator.
- Live lifecycle audit event ledger and behavioral alerts tracking trailing Stop-Loss moves, partial closes, and red-flag SL-widening violations.
- Server-side persistence and delivery of recent trade lifecycle events even during disconnected terminal sessions.
- Unit and Playwright browser E2E test coverage for `/api/live-journal/positions` endpoints, hero metrics, and polling controls.
- Strategy portfolio summary hero strip in Strategies view showing active strategy count, overall compliance discipline rate %, total realized profit, and total net R.
- Interactive strategy rule preset quick-loader with 4 preconfigured rule sets: Trend Following, Day Trading Reversal, Scalp Momentum, and Prop Firm Strict Rules.
- Allowed trading sessions multi-select checklist (Asia, London, New York) and comma-separated allowed symbols input in strategy rule configuration.
- Real-time strategy performance metrics cards on each strategy detailing trade volume, win rate %, realized profit, net R, and adherence rate with 1-click drill-down filtering to the trade ledger.
- Unit and Playwright browser E2E test coverage for strategy rule presets, session/symbol persistence, and UI strategy creation flows.
- Interactive Trading Calendar and Daily P&L Heatmap on the Dashboard with month navigation, profitable day ratio, and 1-click date drill-down to the trade ledger.
- Toggle between currency ($ P/L) and risk-adjusted units (R-Multiple) across calendar days.
- Underwater Drawdown (R) equity curve visualization with crimson depth gradient and high-water mark recovery tracking.
- Aggregate daily summary engine in `/api/dashboard` computing daily trade frequency, win/loss rates, net monetary outcome, and realized R.
- Unit and Playwright browser E2E test coverage for dashboard daily summaries, calendar interactions, and underwater drawdown rendering.
- Slide-over Trade Inspection Drawer in the Trade Ledger revealing deep execution pricing, duration, risk analysis, rule compliance evaluation, and MT5 deals.
- Position lifecycle modification timeline in the trade drawer showing historical trailing Stop-Loss and Take-Profit adjustments.
- In-drawer trade reflection notes editor with real-time persistence to behavioral journal storage.
- Direct jump button from the inspection drawer into interactive candlestick chart replay.
- Unit and Playwright browser E2E test coverage for trade detail inspection, lifecycle history, and drawer workflows.

## 1.1.1 — 2026-10-27

- Grant the GitHub release workflow permission to publish binary assets.

## 1.1.0 — 2026-10-27

### Added

- Recovery factor based on net profit divided by absolute maximum monetary drawdown.
- Average and median closed-trade duration with data-completeness counts.
- Explicit bootstrap-with-replacement and shuffle-without-replacement Monte Carlo modes.
- Simulation horizon, sampling method and model-assumption metadata in quantitative results.
- SHA-256 checksum manifest in tagged GitHub releases.
- Release gap audit covering analytics, persistence, packaging and public-launch risks.

### Changed

- Replaced unconditional “Guaranteed Ruin” language with a qualified critical-risk estimate.
- Dashboard and Markdown report now expose recovery and duration metrics.

### Known limitations

- MAE/MFE is not reported until traceable candle/tick coverage and approximation metadata are persisted.
- Risk-of-ruin results assume representative, stationary R-multiples and do not establish future outcomes.
- `risk_per_trade_pct` is informational while drawdown tolerance is expressed in R.
- Trade-history resampling is not a strategy backtest and does not model changing regimes or clustered trades.
