from __future__ import annotations

from datetime import date

import pandas as pd


def get_limit_up_pool() -> dict[str, dict]:
    """Return today's limit-up pool as {symbol: {name, days, reason}}."""
    try:
        import akshare as ak
        df = ak.stock_zt_pool_em(date=date.today().strftime("%Y%m%d"))
        if df.empty:
            return {}
        rename = {"代码": "symbol", "名称": "name", "连板数": "days", "涨停统计": "reason"}
        df = df.rename(columns={k: v for k, v in rename.items() if k in df.columns})
        if "symbol" not in df.columns:
            return {}
        if "days" not in df.columns:
            df["days"] = 1
        if "reason" not in df.columns:
            df["reason"] = ""
        df["days"] = pd.to_numeric(df["days"], errors="coerce").fillna(1).astype(int)
        return {
            str(row["symbol"]): {
                "name": str(row.get("name", "")),
                "days": int(row["days"]),
                "reason": str(row.get("reason", "")),
            }
            for _, row in df.iterrows()
        }
    except Exception:
        return {}


def get_recent_limit_up_history(days: int = 5) -> dict[str, int]:
    """Return {symbol: max_consecutive_days} for stocks that hit limit-up in recent N days."""
    try:
        import akshare as ak
        from datetime import timedelta

        results: dict[str, int] = {}
        for offset in range(days):
            d = date.today() - timedelta(days=offset)
            try:
                df = ak.stock_zt_pool_em(date=d.strftime("%Y%m%d"))
                if df.empty:
                    continue
                rename = {"代码": "symbol", "连板数": "days"}
                df = df.rename(columns={k: v for k, v in rename.items() if k in df.columns})
                if "symbol" not in df.columns:
                    continue
                if "days" not in df.columns:
                    df["days"] = 1
                df["days"] = pd.to_numeric(df["days"], errors="coerce").fillna(1).astype(int)
                for _, row in df.iterrows():
                    sym = str(row["symbol"])
                    d_val = int(row["days"])
                    if sym not in results or d_val > results[sym]:
                        results[sym] = d_val
            except Exception:
                continue
        return results
    except Exception:
        return {}
