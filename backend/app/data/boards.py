from __future__ import annotations

import pandas as pd


_concept_cache: dict[str, list[str]] | None = None
_hot_boards_cache: list[dict] | None = None


def get_hot_concept_boards(limit: int = 15) -> list[dict]:
    """Return top concept boards by today's gain: [{name, pct_chg, stock_count}]."""
    global _hot_boards_cache
    if _hot_boards_cache is not None:
        return _hot_boards_cache

    try:
        import akshare as ak
        df = ak.stock_board_concept_name_em()
        if df.empty:
            return []
        rename = {"板块名称": "name", "涨跌幅": "pct_chg", "总市值": "market_cap"}
        df = df.rename(columns={k: v for k, v in rename.items() if k in df.columns})
        if "name" not in df.columns or "pct_chg" not in df.columns:
            return []
        df["pct_chg"] = pd.to_numeric(df["pct_chg"], errors="coerce")
        df = df.dropna(subset=["pct_chg"]).sort_values("pct_chg", ascending=False).head(limit)
        _hot_boards_cache = [
            {"name": str(row["name"]), "pct_chg": round(float(row["pct_chg"]), 2)}
            for _, row in df.iterrows()
        ]
        return _hot_boards_cache
    except Exception:
        return []


def get_stock_concepts(symbol: str) -> list[str]:
    """Return concept boards a stock belongs to."""
    global _concept_cache
    if _concept_cache is None:
        _concept_cache = _build_concept_map()
    return _concept_cache.get(symbol, [])


def get_batch_stock_concepts(symbols: list[str]) -> dict[str, list[str]]:
    """Return concept mapping for a batch of symbols."""
    global _concept_cache
    if _concept_cache is None:
        _concept_cache = _build_concept_map()
    return {s: _concept_cache.get(s, []) for s in symbols}


def _build_concept_map() -> dict[str, list[str]]:
    """Build a map of symbol -> list of hot concept names."""
    try:
        import akshare as ak
        hot = get_hot_concept_boards(10)
        if not hot:
            return {}

        result: dict[str, list[str]] = {}
        for board in hot[:8]:
            board_name = board["name"]
            try:
                df = ak.stock_board_concept_cons_em(symbol=board_name)
                if df.empty:
                    continue
                rename = {"代码": "symbol"}
                df = df.rename(columns={k: v for k, v in rename.items() if k in df.columns})
                if "symbol" not in df.columns:
                    continue
                for sym in df["symbol"].astype(str).tolist():
                    if sym not in result:
                        result[sym] = []
                    result[sym].append(board_name)
            except Exception:
                continue
        return result
    except Exception:
        return {}
