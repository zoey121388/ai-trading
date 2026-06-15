from pathlib import Path

import numpy as np
import pandas as pd

from app.schemas.models import BacktestEvent, BacktestResult, EnhancedBacktestResult, StockBar

PROJECT_ROOT = Path(__file__).resolve().parents[3]
HISTORY_CACHE_DIR = PROJECT_ROOT / "data" / "hist_cache"
ROUND_TRIP_COST_PCT = 0.18
SIGNAL_COOLDOWN_DAYS = 3
STOP_LOSS_PCT = -5.0


def run_strategy_backtests(stocks: list[StockBar]) -> list[BacktestResult]:
    enhanced = _run_cached_history_alpha()
    if enhanced:
        return [_to_basic_result(item) for item in enhanced]

    return [
        _simulate("突破确认", "1-2天", [s for s in stocks if s.close > s.ma5 > s.ma10 and s.volume_ratio >= 1.4]),
        _simulate("强势回踩", "3-5天", [s for s in stocks if s.pct_20d >= 12 and abs(s.close - s.ma5) / s.close <= 0.03]),
        _simulate("1-2日反包", "1-2天", [s for s in stocks if s.pct_chg >= 4 and s.volume_ratio >= 1.8]),
    ]


def run_enhanced_backtests() -> list[EnhancedBacktestResult]:
    results = _run_cached_history_alpha()
    if results:
        return results
    return []


def _to_basic_result(enhanced: EnhancedBacktestResult) -> BacktestResult:
    return BacktestResult(
        strategy=enhanced.strategy,
        horizon=enhanced.horizon,
        sample_count=enhanced.sample_count,
        win_rate=enhanced.win_rate,
        avg_return=enhanced.avg_return,
        benchmark_return=enhanced.benchmark_return,
        excess_return=enhanced.excess_return,
        median_return=enhanced.median_return,
        payoff_ratio=enhanced.payoff_ratio,
        max_drawdown=enhanced.max_drawdown,
        note=enhanced.note,
    )


def _simulate(strategy: str, horizon: str, samples: list[StockBar]) -> BacktestResult:
    if not samples:
        return BacktestResult(
            strategy=strategy,
            horizon=horizon,
            sample_count=0,
            win_rate=0,
            avg_return=0,
            max_drawdown=0,
            note="当前样本不足，先观察，不参与比较。",
        )
    proxy_returns = [min(12, max(-8, s.pct_5d * 0.32 + s.pct_chg * 0.25 - max(0, s.turnover - 8) * 0.2)) for s in samples]
    wins = [item for item in proxy_returns if item > 0]
    drawdown = min(proxy_returns) if proxy_returns else 0
    return BacktestResult(
        strategy=strategy,
        horizon=horizon,
        sample_count=len(samples),
        win_rate=round(len(wins) / len(proxy_returns) * 100, 1),
        avg_return=round(float(np.mean(proxy_returns)), 2),
        benchmark_return=0,
        excess_return=round(float(np.mean(proxy_returns)), 2),
        median_return=round(float(np.median(proxy_returns)), 2),
        payoff_ratio=_payoff_ratio(proxy_returns),
        max_drawdown=round(drawdown, 2),
        note="这是基于当前截面数据的粗略代理回测，下一步会接入真实历史信号回放。",
    )


def _run_cached_history_alpha() -> list[EnhancedBacktestResult]:
    frames = _load_cached_history_frames()
    if len(frames) < 5:
        return []

    universe = pd.concat(frames, ignore_index=True).sort_values(["date", "symbol"])
    benchmark_by_horizon = {
        horizon: _benchmark_forward_returns(universe, horizon)
        for horizon in [2, 5]
    }

    specs = [
        ("突破确认", "1-2天", 2, _breakout_events),
        ("强势回踩", "3-5天", 5, _pullback_events),
        ("1-2日反包", "1-2天", 2, _reversal_events),
    ]
    results: list[EnhancedBacktestResult] = []
    for strategy, horizon_label, max_hold, matcher in specs:
        events = _collect_events_with_exit(frames, matcher, max_hold)
        results.append(_summarize_enhanced_events(strategy, horizon_label, events, benchmark_by_horizon[max_hold]))
    return results


def _collect_events_with_exit(
    frames: list[pd.DataFrame], matcher, max_hold: int
) -> list[BacktestEvent]:
    all_events: list[BacktestEvent] = []
    for frame in frames:
        signal_indices = matcher(frame)
        for sig_idx in signal_indices:
            event = _simulate_trade(frame, sig_idx, max_hold)
            if event:
                all_events.append(event)
    return all_events


def _simulate_trade(df: pd.DataFrame, signal_idx: int, max_hold: int) -> BacktestEvent | None:
    if signal_idx + 1 >= len(df):
        return None

    entry_row = df.iloc[signal_idx]
    next_row = df.iloc[signal_idx + 1]

    next_open = float(next_row["open"])
    next_high = float(next_row["high"])
    next_low = float(next_row["low"])
    prev_close = float(entry_row["close"])

    if prev_close > 0 and (next_open - prev_close) / prev_close >= 0.095:
        return None

    entry_price = next_open
    if entry_price <= 0:
        return None

    exit_price = entry_price
    exit_date = str(next_row["date"])
    exit_reason = "到期"
    holding_days = 1

    ma5_at_entry = float(entry_row["ma5"]) if pd.notna(entry_row.get("ma5")) else entry_price * 0.95
    stop_price = min(ma5_at_entry, entry_price * (1 + STOP_LOSS_PCT / 100))

    for day_offset in range(1, max_hold + 1):
        trade_idx = signal_idx + 1 + day_offset
        if trade_idx >= len(df):
            exit_price = float(df.iloc[-1]["close"])
            exit_date = str(df.iloc[-1]["date"])
            exit_reason = "数据结束"
            holding_days = day_offset
            break

        day_row = df.iloc[trade_idx]
        day_low = float(day_row["low"])
        day_close = float(day_row["close"])
        day_ma5 = float(day_row["ma5"]) if pd.notna(day_row.get("ma5")) else stop_price

        if day_low <= stop_price:
            exit_price = stop_price
            exit_date = str(day_row["date"])
            exit_reason = "止损"
            holding_days = day_offset
            break

        if day_close < day_ma5 and day_offset >= 1:
            exit_price = day_close
            exit_date = str(day_row["date"])
            exit_reason = "跌破5日线"
            holding_days = day_offset
            break

        if day_offset == max_hold:
            exit_price = day_close
            exit_date = str(day_row["date"])
            exit_reason = "到期"
            holding_days = day_offset
            break

    return_pct = round((exit_price / entry_price - 1) * 100 - ROUND_TRIP_COST_PCT, 2)

    return BacktestEvent(
        date=str(entry_row["date"]),
        symbol=str(entry_row["symbol"]),
        entry_price=round(entry_price, 2),
        exit_price=round(exit_price, 2),
        exit_date=exit_date,
        exit_reason=exit_reason,
        return_pct=return_pct,
        holding_days=holding_days,
    )


def _load_cached_history_frames() -> list[pd.DataFrame]:
    frames: list[pd.DataFrame] = []
    for path in sorted(HISTORY_CACHE_DIR.glob("*.csv")):
        if path.name.startswith("failures-"):
            continue
        frame = pd.read_csv(path)
        if frame.empty or len(frame) < 32:
            continue
        try:
            normalized = _normalize_history_frame(path.stem, frame)
        except Exception:
            continue
        frames.append(normalized)
    return frames


def _normalize_history_frame(symbol: str, frame: pd.DataFrame) -> pd.DataFrame:
    df = frame.rename(
        columns={
            "日期": "date",
            "开盘": "open",
            "收盘": "close",
            "最高": "high",
            "最低": "low",
            "成交量": "volume",
            "成交额": "amount",
            "涨跌幅": "pct_chg",
            "换手率": "turnover",
        }
    ).copy()
    required = ["date", "open", "close", "high", "low", "volume", "amount", "pct_chg", "turnover"]
    df = df[[col for col in required if col in df.columns]].dropna()
    for col in ["open", "close", "high", "low", "volume", "amount", "pct_chg", "turnover"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna().sort_values("date").reset_index(drop=True)
    df["symbol"] = symbol
    df["ma5"] = df["close"].rolling(5).mean()
    df["ma10"] = df["close"].rolling(10).mean()
    df["ma20"] = df["close"].rolling(20).mean()
    df["high_20d"] = df["high"].rolling(20).max()
    df["low_20d"] = df["low"].rolling(20).min()
    df["pct_5d"] = df["close"].pct_change(5) * 100
    df["pct_20d"] = df["close"].pct_change(20) * 100
    df["volume_ratio"] = df["volume"] / df["volume"].shift(1).rolling(5).mean()
    return df.dropna().reset_index(drop=True)


def _breakout_events(df: pd.DataFrame) -> list[int]:
    mask = (
        (df["close"] > df["ma5"])
        & (df["ma5"] > df["ma10"])
        & (df["close"] >= df["high_20d"] * 0.96)
        & (df["volume_ratio"] >= 1.4)
        & (df["pct_5d"] >= 5)
        & (df["turnover"] >= 2)
    )
    return _indices_with_cooldown(df, mask)


def _pullback_events(df: pd.DataFrame) -> list[int]:
    near_ma5 = (df["close"] - df["ma5"]).abs() / df["close"] <= 0.025
    mask = (
        (df["pct_20d"] >= 12)
        & near_ma5
        & (df["close"] > df["ma20"])
        & (df["pct_chg"] > -3)
        & (df["volume_ratio"] <= 2.2)
    )
    return _indices_with_cooldown(df, mask)


def _reversal_events(df: pd.DataFrame) -> list[int]:
    mask = (
        (df["pct_chg"] >= 4)
        & (df["volume_ratio"] >= 1.8)
        & (df["close"] > df["ma10"])
        & (df["pct_5d"] >= 3)
        & (df["turnover"] >= 4)
    )
    return _indices_with_cooldown(df, mask)


def _indices_with_cooldown(df: pd.DataFrame, mask: pd.Series) -> list[int]:
    indices: list[int] = []
    last_idx = -10_000
    for idx in df.index[mask]:
        if int(idx) - last_idx <= SIGNAL_COOLDOWN_DAYS:
            continue
        indices.append(int(idx))
        last_idx = int(idx)
    return indices


def _benchmark_forward_returns(universe: pd.DataFrame, horizon: int) -> dict[str, float]:
    fwd_col = f"fwd_{horizon}d"
    if fwd_col not in universe.columns:
        universe[fwd_col] = (universe.groupby("symbol")["close"].shift(-horizon) / universe["close"] - 1) * 100
    grouped = universe.dropna(subset=[fwd_col]).groupby("date")[fwd_col].mean()
    return {str(date): float(value) for date, value in grouped.items()}


def _summarize_enhanced_events(
    strategy: str,
    horizon: str,
    events: list[BacktestEvent],
    benchmark_by_date: dict[str, float],
) -> EnhancedBacktestResult:
    if not events:
        return EnhancedBacktestResult(
            strategy=strategy,
            horizon=horizon,
            sample_count=0,
            win_rate=0,
            avg_return=0,
            benchmark_return=0,
            excess_return=0,
            median_return=0,
            payoff_ratio=0,
            max_drawdown=0,
            max_consecutive_loss=0,
            equity_curve=[],
            events=[],
            note="缓存历史样本里没有触发事件，暂不判断 alpha。",
        )

    returns = [event.return_pct for event in events]
    benchmarks = [benchmark_by_date.get(event.date, 0) for event in events]
    excess = [ret - bench for ret, bench in zip(returns, benchmarks)]

    equity = [100.0]
    for ret in returns:
        equity.append(round(equity[-1] * (1 + ret / 100), 2))

    peak = equity[0]
    max_dd = 0.0
    for value in equity:
        if value > peak:
            peak = value
        dd = (value - peak) / peak * 100
        if dd < max_dd:
            max_dd = dd

    max_consec_loss = 0
    current_streak = 0
    for ret in returns:
        if ret < 0:
            current_streak += 1
            max_consec_loss = max(max_consec_loss, current_streak)
        else:
            current_streak = 0

    stop_loss_count = sum(1 for e in events if e.exit_reason == "止损")
    ma_exit_count = sum(1 for e in events if e.exit_reason == "跌破5日线")

    note = (
        f"历史事件回放（T+1买入），已扣 {ROUND_TRIP_COST_PCT}% 成本。"
        f"止损触发 {stop_loss_count} 次，跌破5日线退出 {ma_exit_count} 次。"
        f"同股冷却 {SIGNAL_COOLDOWN_DAYS} 天，排除次日一字涨停。"
    )

    return EnhancedBacktestResult(
        strategy=strategy,
        horizon=horizon,
        sample_count=len(returns),
        win_rate=round(sum(1 for ret in returns if ret > 0) / len(returns) * 100, 1),
        avg_return=round(float(np.mean(returns)), 2),
        benchmark_return=round(float(np.mean(benchmarks)), 2),
        excess_return=round(float(np.mean(excess)), 2),
        median_return=round(float(np.median(returns)), 2),
        payoff_ratio=_payoff_ratio(returns),
        max_drawdown=round(max_dd, 2),
        max_consecutive_loss=max_consec_loss,
        equity_curve=equity,
        events=events[-50:],
        note=note,
    )


def _payoff_ratio(returns: list[float]) -> float:
    wins = [ret for ret in returns if ret > 0]
    losses = [abs(ret) for ret in returns if ret < 0]
    if not wins or not losses:
        return 0
    return round(float(np.mean(wins) / np.mean(losses)), 2)
