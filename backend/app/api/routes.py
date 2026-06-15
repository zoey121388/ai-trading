from time import monotonic

from fastapi import APIRouter, HTTPException

from app.ai.explainer import explain_candidate
from app.backtest.engine import run_enhanced_backtests, run_strategy_backtests
from app.data.boards import get_batch_stock_concepts, get_hot_concept_boards
from app.data.kline import get_stock_kline
from app.data.market import get_market_snapshot
from app.review.journal import get_review_prompts
from app.risk.rules import build_trade_plan
from app.strategy.selector import select_candidates

router = APIRouter()

DASHBOARD_CACHE_SECONDS = 60
_dashboard_cache: dict[str, object] = {"expires_at": 0.0, "payload": None}


@router.get("/dashboard")
def dashboard() -> dict:
    cached = _dashboard_cache["payload"]
    if cached is not None and monotonic() < float(_dashboard_cache["expires_at"]):
        return cached

    snapshot = get_market_snapshot()
    candidates = select_candidates(snapshot.stocks)
    explained = [explain_candidate(candidate) for candidate in candidates]
    backtests = run_strategy_backtests(snapshot.stocks)

    concept_symbols = [c.symbol for c in explained]
    concepts_map = get_batch_stock_concepts(concept_symbols)
    hot_boards = get_hot_concept_boards(10)

    candidates_data = []
    for item in explained:
        d = item.model_dump()
        d["concepts"] = concepts_map.get(item.symbol, [])
        candidates_data.append(d)

    payload = {
        "market": snapshot.model_dump(),
        "candidates": candidates_data,
        "backtests": [item.model_dump() for item in backtests],
        "tradePlan": build_trade_plan(explained, snapshot).model_dump(),
        "hotBoards": hot_boards,
        "reviewPrompts": get_review_prompts(),
        "cache": {"ttlSeconds": DASHBOARD_CACHE_SECONDS},
    }
    _dashboard_cache["payload"] = payload
    _dashboard_cache["expires_at"] = monotonic() + DASHBOARD_CACHE_SECONDS
    return payload


@router.get("/candidates")
def candidates() -> dict:
    snapshot = get_market_snapshot()
    return {"items": [explain_candidate(item).model_dump() for item in select_candidates(snapshot.stocks)]}


@router.get("/backtests")
def backtests() -> dict:
    snapshot = get_market_snapshot()
    return {"items": [item.model_dump() for item in run_strategy_backtests(snapshot.stocks)]}


@router.get("/stock/{symbol}/kline")
def stock_kline(symbol: str, limit: int = 120) -> dict:
    result = get_stock_kline(symbol, limit=min(limit, 250))
    if result is None:
        raise HTTPException(status_code=404, detail=f"No history data for {symbol}")
    return result.model_dump()


@router.get("/backtests/enhanced")
def backtests_enhanced() -> dict:
    results = run_enhanced_backtests()
    return {"items": [item.model_dump() for item in results]}
