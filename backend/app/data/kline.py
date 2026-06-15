from pathlib import Path

import numpy as np
import pandas as pd

from app.schemas.models import KlineBar, KlineResponse, SignalEvent

PROJECT_ROOT = Path(__file__).resolve().parents[3]
HISTORY_CACHE_DIR = PROJECT_ROOT / "data" / "hist_cache"


def get_stock_kline(symbol: str, limit: int = 120) -> KlineResponse | None:
    cache_path = HISTORY_CACHE_DIR / f"{symbol}.csv"
    if not cache_path.exists():
        return None

    df = pd.read_csv(cache_path)
    if df.empty or len(df) < 5:
        return None

    df = df.rename(columns={
        "日期": "date",
        "开盘": "open",
        "收盘": "close",
        "最高": "high",
        "最低": "low",
        "成交量": "volume",
        "成交额": "amount",
        "涨跌幅": "pct_chg",
        "换手率": "turnover",
    })

    required = ["date", "open", "close", "high", "low", "volume", "amount", "pct_chg", "turnover"]
    df = df[[col for col in required if col in df.columns]].dropna()
    for col in ["open", "close", "high", "low", "volume", "amount", "pct_chg", "turnover"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna().sort_values("date").reset_index(drop=True)

    df["ma5"] = df["close"].rolling(5).mean()
    df["ma10"] = df["close"].rolling(10).mean()
    df["ma20"] = df["close"].rolling(20).mean()

    df = df.tail(limit).reset_index(drop=True)

    bars = []
    for _, row in df.iterrows():
        bars.append(KlineBar(
            date=str(row["date"]),
            open=round(float(row["open"]), 2),
            close=round(float(row["close"]), 2),
            high=round(float(row["high"]), 2),
            low=round(float(row["low"]), 2),
            volume=float(row["volume"]),
            amount=float(row["amount"]),
            pct_chg=round(float(row["pct_chg"]), 2),
            turnover=round(float(row["turnover"]), 2),
            ma5=round(float(row["ma5"]), 2) if pd.notna(row["ma5"]) else None,
            ma10=round(float(row["ma10"]), 2) if pd.notna(row["ma10"]) else None,
            ma20=round(float(row["ma20"]), 2) if pd.notna(row["ma20"]) else None,
        ))

    signals = _detect_signals(df)

    high_20d = float(df["high"].tail(20).max()) if len(df) >= 20 else None
    low_20d = float(df["low"].tail(20).min()) if len(df) >= 20 else None

    name = _lookup_name(symbol)

    return KlineResponse(
        symbol=symbol,
        name=name,
        bars=bars,
        signals=signals,
        high_20d=round(high_20d, 2) if high_20d else None,
        low_20d=round(low_20d, 2) if low_20d else None,
    )


def _detect_signals(df: pd.DataFrame) -> list[SignalEvent]:
    if len(df) < 21:
        return []

    df = df.copy()
    df["high_20d"] = df["high"].rolling(20).max()
    df["pct_5d"] = df["close"].pct_change(5) * 100
    df["pct_20d"] = df["close"].pct_change(20) * 100
    df["volume_ratio"] = df["volume"] / df["volume"].shift(1).rolling(5).mean()

    signals: list[SignalEvent] = []
    for idx in range(20, len(df)):
        row = df.iloc[idx]
        if pd.isna(row.get("ma5")) or pd.isna(row.get("ma10")) or pd.isna(row.get("ma20")):
            continue

        close = float(row["close"])
        ma5 = float(row["ma5"])
        ma10 = float(row["ma10"])
        ma20 = float(row["ma20"])
        high_20d = float(row["high_20d"]) if pd.notna(row["high_20d"]) else close
        vr = float(row["volume_ratio"]) if pd.notna(row["volume_ratio"]) else 1.0
        pct_5d = float(row["pct_5d"]) if pd.notna(row["pct_5d"]) else 0
        pct_20d = float(row["pct_20d"]) if pd.notna(row["pct_20d"]) else 0
        pct_chg = float(row["pct_chg"])
        turnover = float(row["turnover"])

        breakout_checks = [
            close > ma5 > ma10,
            close >= high_20d * 0.96,
            vr >= 1.4,
            pct_5d >= 5,
            turnover >= 2,
        ]
        if sum(breakout_checks) >= 4:
            score = 58 + sum(breakout_checks) * 7 + min(12, int(pct_20d / 3))
            signals.append(SignalEvent(date=str(row["date"]), style="突破确认", score=min(score, 95)))
            continue

        near_ma5 = abs(close - ma5) / close <= 0.025
        pullback_checks = [
            pct_20d >= 12,
            near_ma5,
            close > ma20,
            pct_chg > -3,
            vr <= 2.2,
        ]
        if sum(pullback_checks) >= 4:
            score = 56 + sum(pullback_checks) * 7 + min(10, int(pct_20d / 4))
            signals.append(SignalEvent(date=str(row["date"]), style="强势回踩", score=min(score, 92)))
            continue

        reversal_checks = [
            pct_chg >= 4,
            vr >= 1.8,
            close > ma10,
            pct_5d >= 3,
            turnover >= 4,
        ]
        if sum(reversal_checks) >= 4:
            score = 54 + sum(reversal_checks) * 7 + min(10, int(turnover))
            signals.append(SignalEvent(date=str(row["date"]), style="1-2日反包", score=min(score, 90)))

    return signals


def _lookup_name(symbol: str) -> str:
    names_map = {
        "300750": "宁德时代", "002475": "立讯精密", "600519": "贵州茅台",
        "603986": "兆易创新", "000977": "浪潮信息", "601012": "隆基绿能",
        "300059": "东方财富", "002230": "科大讯飞", "000063": "中兴通讯",
        "600584": "长电科技",
    }
    return names_map.get(symbol, symbol)
