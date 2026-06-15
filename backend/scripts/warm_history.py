from __future__ import annotations

import argparse
import sys
from pathlib import Path

import akshare as ak
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))

from app.data.market import (  # noqa: E402
    HISTORY_CACHE_DIR,
    _load_history_with_cache,
    _normalize_symbol,
    _read_failed_history_symbols,
    _record_failed_history_symbol,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Warm A-share historical daily K-line cache.")
    parser.add_argument("--limit", type=int, default=200, help="Top turnover stocks to warm.")
    parser.add_argument("--force-retry", action="store_true", help="Delete today's failure list before warming.")
    args = parser.parse_args()

    if args.force_retry:
        failure_file = HISTORY_CACHE_DIR / f"failures-{pd.Timestamp.today().date().isoformat()}.txt"
        failure_file.unlink(missing_ok=True)

    spot = _load_spot_frame()
    symbols = [_normalize_symbol(str(symbol)) for symbol in spot["代码"].head(args.limit)]
    failed_symbols = _read_failed_history_symbols()
    success = 0
    failed = 0
    skipped = 0

    for index, symbol in enumerate(symbols, start=1):
        if symbol in failed_symbols:
            skipped += 1
            print(f"[{index}/{len(symbols)}] skip {symbol}: failed earlier today")
            continue
        try:
            hist = _load_history_with_cache(ak, symbol)
        except Exception as exc:
            failed += 1
            _record_failed_history_symbol(symbol)
            failed_symbols.add(symbol)
            print(f"[{index}/{len(symbols)}] fail {symbol}: {type(exc).__name__}: {exc}")
            continue
        success += 1
        print(f"[{index}/{len(symbols)}] ok {symbol}: {len(hist)} rows")

    print(f"done success={success} failed={failed} skipped={skipped} cache_dir={HISTORY_CACHE_DIR}")


def _load_spot_frame() -> pd.DataFrame:
    try:
        frame = ak.stock_zh_a_spot_em()
    except Exception:
        frame = ak.stock_zh_a_spot()

    if "成交额" not in frame.columns or "代码" not in frame.columns:
        raise RuntimeError("AKShare spot frame missing required columns")
    frame = frame.copy()
    frame["成交额"] = pd.to_numeric(frame["成交额"], errors="coerce")
    return frame.dropna(subset=["成交额"]).sort_values("成交额", ascending=False)


if __name__ == "__main__":
    main()
