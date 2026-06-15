from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from random import Random

import numpy as np
import pandas as pd

from app.schemas.models import MarketSnapshot, StockBar

HISTORY_ENRICH_LIMIT = 200
HISTORY_LOOKBACK_DAYS = 220
PROJECT_ROOT = Path(__file__).resolve().parents[3]
HISTORY_CACHE_DIR = PROJECT_ROOT / "data" / "hist_cache"


def get_market_snapshot() -> MarketSnapshot:
    market_stats = None
    try:
        stocks, source, market_stats = _load_akshare_snapshot()
    except Exception as exc:
        stocks = _load_sample_snapshot()
        source = f"sample ({type(exc).__name__})"

    strong_up_count = market_stats["strong_up_count"] if market_stats else sum(1 for item in stocks if item.pct_chg >= 9.5)
    strong_down_count = market_stats["strong_down_count"] if market_stats else sum(1 for item in stocks if item.pct_chg <= -9.5)
    avg_pct = market_stats["avg_pct"] if market_stats else float(np.mean([item.pct_chg for item in stocks])) if stocks else 0.0
    sentiment = _sentiment_score(avg_pct, strong_up_count, strong_down_count)
    boards = _strongest_boards(stocks)

    return MarketSnapshot(
        trade_date=date.today().isoformat(),
        data_source=source,
        index_pct_chg=round(avg_pct, 2),
        strong_up_count=strong_up_count,
        strong_down_count=strong_down_count,
        history_ready_count=sum(1 for item in stocks if item.history_ready),
        strongest_boards=boards,
        sentiment_score=sentiment,
        summary=_summary(sentiment, source),
        stocks=stocks,
    )


def _load_akshare_snapshot() -> tuple[list[StockBar], str, dict[str, float | int]]:
    import akshare as ak

    errors: list[str] = []
    loaders = [
        ("akshare-eastmoney", ak.stock_zh_a_spot_em),
        ("akshare-sina", ak.stock_zh_a_spot),
    ]

    for source, loader in loaders:
        try:
            frame = loader()
            stats = _spot_market_stats(frame)
            stocks = _akshare_frame_to_stocks(frame)
            if stocks:
                return stocks, f"{source}+history", stats
        except Exception as exc:
            errors.append(f"{source}: {type(exc).__name__}: {exc}")

    raise RuntimeError("；".join(errors) or "AKShare returned no usable data")


def _spot_market_stats(df: pd.DataFrame) -> dict[str, float | int]:
    if "涨跌幅" not in df.columns:
        return {"avg_pct": 0.0, "strong_up_count": 0, "strong_down_count": 0}
    pct = pd.to_numeric(df["涨跌幅"], errors="coerce").dropna()
    return {
        "avg_pct": round(float(pct.mean()), 2) if not pct.empty else 0.0,
        "strong_up_count": int((pct >= 9.5).sum()),
        "strong_down_count": int((pct <= -9.5).sum()),
    }


def _akshare_frame_to_stocks(df: pd.DataFrame) -> list[StockBar]:
    if df.empty:
        raise RuntimeError("AKShare returned empty data")

    rename = {
        "代码": "symbol",
        "名称": "name",
        "最新价": "close",
        "涨跌幅": "pct_chg",
        "换手率": "turnover",
        "成交额": "amount",
        "量比": "volume_ratio",
    }
    df = df.rename(columns=rename)
    required = ["symbol", "name", "close", "pct_chg", "amount"]
    optional_defaults = {
        "turnover": None,
        "volume_ratio": 1.15,
    }
    for col, default in optional_defaults.items():
        if col not in df.columns:
            df[col] = default
    df = df[[col for col in ["symbol", "name", "close", "pct_chg", "turnover", "amount", "volume_ratio"] if col in df.columns]].dropna(subset=required)
    numeric_cols = ["close", "pct_chg", "turnover", "amount", "volume_ratio"]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    df["amount_yi"] = pd.to_numeric(df["amount"], errors="coerce") / 100000000
    if df["turnover"].isna().all():
        # Sina spot data does not include turnover. Use a conservative liquidity proxy
        # so the short-term selector can still compare candidates from real quotes.
        df["turnover"] = np.clip(df["amount_yi"] / 4, 0.5, 12)
    df["volume_ratio"] = df["volume_ratio"].fillna(1.15)
    df = df.dropna(subset=["close", "pct_chg", "turnover", "amount_yi", "volume_ratio"])
    df = df.sort_values("amount_yi", ascending=False).head(800).copy()
    df = _attach_history_metrics(df)

    rng = Random(42)
    stocks: list[StockBar] = []
    for row in df.to_dict("records"):
        close = float(row["close"])
        if bool(row.get("history_ready", False)):
            pct_5d = float(row["pct_5d"])
            pct_20d = float(row["pct_20d"])
            ma5 = float(row["ma5"])
            ma10 = float(row["ma10"])
            ma20 = float(row["ma20"])
            high_20d = float(row["high_20d"])
            low_20d = float(row["low_20d"])
        else:
            pct_5d = float(row["pct_chg"]) + rng.gauss(1.5, 4.0)
            pct_20d = pct_5d + rng.gauss(4.0, 8.0)
            ma20 = close / (1 + pct_20d / 100) if pct_20d > -95 else close
            ma10 = close / (1 + pct_5d / 120)
            ma5 = close / (1 + float(row["pct_chg"]) / 160)
            high_20d = close * (1 + max(pct_20d, 1) / 100)
            low_20d = close * 0.86
        name = str(row["name"])
        stocks.append(
            StockBar(
                symbol=str(row["symbol"]),
                name=name,
                board=_infer_board(str(row["symbol"])),
                close=round(close, 2),
                pct_chg=round(float(row["pct_chg"]), 2),
                turnover=round(float(row.get("turnover", 0) or 0), 2),
                amount=round(float(row.get("amount_yi", 0) or 0), 2),
                volume_ratio=round(float(row.get("volume_ratio", 1) or 1), 2),
                ma5=round(ma5, 2),
                ma10=round(ma10, 2),
                ma20=round(ma20, 2),
                high_20d=round(high_20d, 2),
                low_20d=round(low_20d, 2),
                pct_5d=round(pct_5d, 2),
                pct_20d=round(pct_20d, 2),
                limit_up_recent=float(row["pct_chg"]) >= 9.5 or pct_5d >= 16,
                is_st="ST" in name.upper(),
                history_ready=bool(row.get("history_ready", False)),
            )
        )
    return stocks


def _attach_history_metrics(df: pd.DataFrame) -> pd.DataFrame:
    enriched = df.copy()
    metric_cols = ["ma5", "ma10", "ma20", "high_20d", "low_20d", "pct_5d", "pct_20d"]
    for col in metric_cols:
        enriched[col] = np.nan
    enriched["history_ready"] = False

    import akshare as ak

    failed_symbols = _read_failed_history_symbols()
    for idx, row in enriched.head(HISTORY_ENRICH_LIMIT).iterrows():
        symbol = _normalize_symbol(str(row["symbol"]))
        if symbol in failed_symbols:
            continue
        try:
            hist = _load_history_with_cache(ak, symbol)
            metrics = _history_metrics(hist, float(row["close"]))
        except Exception:
            _record_failed_history_symbol(symbol)
            continue
        for key, value in metrics.items():
            enriched.at[idx, key] = value
        enriched.at[idx, "history_ready"] = True

    return enriched


def _load_history_with_cache(ak, symbol: str) -> pd.DataFrame:
    HISTORY_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_path = HISTORY_CACHE_DIR / f"{symbol}.csv"
    today = date.today().isoformat()

    if cache_path.exists():
        cached = pd.read_csv(cache_path)
        if not cached.empty and str(cached["日期"].iloc[-1]) >= today:
            return cached

    start_date = (date.today() - timedelta(days=HISTORY_LOOKBACK_DAYS)).strftime("%Y%m%d")
    hist = ak.stock_zh_a_hist(symbol=symbol, period="daily", start_date=start_date, adjust="qfq")
    if hist.empty:
        raise RuntimeError(f"empty history for {symbol}")
    hist.to_csv(cache_path, index=False)
    return hist


def _history_failure_path() -> Path:
    HISTORY_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    return HISTORY_CACHE_DIR / f"failures-{date.today().isoformat()}.txt"


def _read_failed_history_symbols() -> set[str]:
    path = _history_failure_path()
    if not path.exists():
        return set()
    return {line.strip() for line in path.read_text().splitlines() if line.strip()}


def _record_failed_history_symbol(symbol: str) -> None:
    path = _history_failure_path()
    existing = _read_failed_history_symbols()
    if symbol in existing:
        return
    with path.open("a", encoding="utf-8") as handle:
        handle.write(f"{symbol}\n")


def _history_metrics(hist: pd.DataFrame, current_close: float) -> dict[str, float]:
    required = ["收盘", "最高", "最低"]
    if any(col not in hist.columns for col in required) or len(hist) < 21:
        raise RuntimeError("history frame missing required columns")

    closes = pd.to_numeric(hist["收盘"], errors="coerce").dropna().copy()
    highs = pd.to_numeric(hist["最高"], errors="coerce").dropna()
    lows = pd.to_numeric(hist["最低"], errors="coerce").dropna()
    if len(closes) < 21 or len(highs) < 20 or len(lows) < 20:
        raise RuntimeError("history frame has insufficient rows")

    closes.iloc[-1] = current_close
    return {
        "ma5": float(closes.tail(5).mean()),
        "ma10": float(closes.tail(10).mean()),
        "ma20": float(closes.tail(20).mean()),
        "high_20d": float(max(highs.tail(20).max(), current_close)),
        "low_20d": float(min(lows.tail(20).min(), current_close)),
        "pct_5d": float((current_close / closes.iloc[-6] - 1) * 100),
        "pct_20d": float((current_close / closes.iloc[-21] - 1) * 100),
    }


def _load_sample_snapshot() -> list[StockBar]:
    raw = [
        ("300750", "宁德时代", "新能源", 198.4, 2.8, 3.4, 42.1, 1.6, 196.1, 191.2, 184.5, 204.0, 166.0, 7.2, 18.4, False),
        ("002475", "立讯精密", "消费电子", 35.8, 4.9, 5.1, 31.5, 2.2, 34.9, 33.7, 31.6, 36.2, 27.8, 9.8, 22.7, True),
        ("600519", "贵州茅台", "白酒", 1528.0, -0.8, 0.4, 24.0, 0.8, 1532.0, 1544.0, 1568.0, 1605.0, 1488.0, -1.5, -4.2, False),
        ("603986", "兆易创新", "半导体", 91.2, 6.4, 6.8, 22.4, 2.6, 87.5, 84.2, 79.6, 94.0, 70.1, 13.8, 28.2, True),
        ("000977", "浪潮信息", "算力", 48.6, 3.5, 7.2, 27.7, 1.9, 47.8, 45.1, 42.3, 50.2, 38.4, 10.1, 25.4, False),
        ("601012", "隆基绿能", "光伏", 17.3, 1.6, 2.8, 18.9, 1.2, 17.1, 16.8, 16.1, 18.0, 14.6, 5.1, 10.2, False),
        ("300059", "东方财富", "金融科技", 13.8, 5.7, 8.5, 36.8, 2.4, 13.2, 12.8, 12.1, 14.0, 10.9, 11.6, 24.1, True),
        ("002230", "科大讯飞", "人工智能", 44.9, 2.1, 4.5, 16.4, 1.5, 44.2, 42.5, 40.8, 46.1, 36.7, 7.9, 19.5, False),
        ("000063", "中兴通讯", "通信设备", 31.4, -1.9, 3.0, 20.6, 0.9, 32.0, 31.2, 30.1, 33.9, 28.8, 0.4, 8.1, False),
        ("600584", "长电科技", "封测", 29.7, 7.8, 9.6, 25.2, 3.1, 28.1, 27.3, 25.8, 30.1, 22.5, 16.5, 31.8, True),
    ]
    return [
        StockBar(
            symbol=symbol,
            name=name,
            board=board,
            close=close,
            pct_chg=pct_chg,
            turnover=turnover,
            amount=amount,
            volume_ratio=volume_ratio,
            ma5=ma5,
            ma10=ma10,
            ma20=ma20,
            high_20d=high_20d,
            low_20d=low_20d,
            pct_5d=pct_5d,
            pct_20d=pct_20d,
            limit_up_recent=limit_up_recent,
            history_ready=True,
        )
        for symbol, name, board, close, pct_chg, turnover, amount, volume_ratio, ma5, ma10, ma20, high_20d, low_20d, pct_5d, pct_20d, limit_up_recent in raw
    ]


def _infer_board(symbol: str) -> str:
    normalized = _normalize_symbol(symbol)
    if symbol.lower().startswith("bj") or normalized.startswith(("43", "83", "87", "92")):
        return "北交所"
    if normalized.startswith("30"):
        return "创业板"
    if normalized.startswith("68"):
        return "科创板"
    if normalized.startswith("60"):
        return "沪市主板"
    return "深市主板"


def _normalize_symbol(symbol: str) -> str:
    return symbol.lower().removeprefix("sh").removeprefix("sz").removeprefix("bj")


def _strongest_boards(stocks: list[StockBar]) -> list[str]:
    if not stocks:
        return []
    df = pd.DataFrame([item.model_dump() for item in stocks])
    return df.groupby("board")["pct_chg"].mean().sort_values(ascending=False).head(4).index.tolist()


def _sentiment_score(avg_pct: float, strong_up_count: int, strong_down_count: int) -> int:
    score = 50 + avg_pct * 8 + strong_up_count * 3 - strong_down_count * 4
    return int(max(0, min(100, round(score))))


def _summary(score: int, source: str) -> str:
    if score >= 70:
        mode = "情绪偏强，可以重点观察强势回踩和突破确认。"
    elif score >= 45:
        mode = "情绪中性，适合轻仓试错，等待更明确的确认。"
    else:
        mode = "情绪偏弱，应减少交易频率，优先做复盘和观察。"
    return f"{mode} 数据源：{source}。"
