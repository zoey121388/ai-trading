from fastapi import APIRouter

from app.db import get_db
from app.schemas.models import (
    ReviewCreate,
    ReviewEntry,
    StrategyStats,
    TradeCreate,
    TradeRecord,
)

router = APIRouter()


@router.post("/trades")
def create_trade(trade: TradeCreate) -> dict:
    return_pct = None
    if trade.sell_price and trade.buy_price > 0:
        return_pct = round((trade.sell_price / trade.buy_price - 1) * 100, 2)

    with get_db() as conn:
        cursor = conn.execute(
            """INSERT INTO trades (symbol, name, strategy, buy_date, buy_price, sell_date, sell_price, position_pct, return_pct, note)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (trade.symbol, trade.name, trade.strategy, trade.buy_date, trade.buy_price,
             trade.sell_date, trade.sell_price, trade.position_pct, return_pct, trade.note),
        )
        trade_id = cursor.lastrowid
    return {"id": trade_id, "return_pct": return_pct}


@router.put("/trades/{trade_id}")
def update_trade(trade_id: int, trade: TradeCreate) -> dict:
    return_pct = None
    if trade.sell_price and trade.buy_price > 0:
        return_pct = round((trade.sell_price / trade.buy_price - 1) * 100, 2)

    with get_db() as conn:
        conn.execute(
            """UPDATE trades SET symbol=?, name=?, strategy=?, buy_date=?, buy_price=?,
               sell_date=?, sell_price=?, position_pct=?, return_pct=?, note=?
               WHERE id=?""",
            (trade.symbol, trade.name, trade.strategy, trade.buy_date, trade.buy_price,
             trade.sell_date, trade.sell_price, trade.position_pct, return_pct, trade.note, trade_id),
        )
    return {"id": trade_id, "return_pct": return_pct}


@router.get("/trades")
def list_trades(limit: int = 50) -> dict:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM trades ORDER BY buy_date DESC, id DESC LIMIT ?", (limit,)
        ).fetchall()
    return {"items": [_row_to_trade(row) for row in rows]}


@router.get("/trades/stats")
def trade_stats() -> dict:
    with get_db() as conn:
        rows = conn.execute(
            """SELECT strategy, COUNT(*) as cnt,
                      SUM(CASE WHEN return_pct > 0 THEN 1 ELSE 0 END) as wins,
                      AVG(return_pct) as avg_ret,
                      AVG(CASE WHEN return_pct > 0 THEN return_pct END) as avg_win,
                      AVG(CASE WHEN return_pct < 0 THEN ABS(return_pct) END) as avg_loss
               FROM trades WHERE return_pct IS NOT NULL
               GROUP BY strategy"""
        ).fetchall()

    from app.backtest.engine import run_enhanced_backtests
    backtest_map = {}
    try:
        for bt in run_enhanced_backtests():
            backtest_map[bt.strategy] = bt
    except Exception:
        pass

    stats = []
    for row in rows:
        strategy = row["strategy"]
        cnt = row["cnt"]
        wins = row["wins"] or 0
        avg_ret = round(row["avg_ret"] or 0, 2)
        avg_win = row["avg_win"] or 0
        avg_loss = row["avg_loss"] or 1
        payoff = round(avg_win / avg_loss, 2) if avg_loss > 0 else 0

        bt = backtest_map.get(strategy)
        stats.append(StrategyStats(
            strategy=strategy,
            trade_count=cnt,
            win_rate=round(wins / cnt * 100, 1) if cnt > 0 else 0,
            avg_return=avg_ret,
            payoff_ratio=payoff,
            backtest_win_rate=bt.win_rate if bt else None,
            backtest_avg_return=bt.avg_return if bt else None,
        ))
    return {"items": [s.model_dump() for s in stats]}


@router.post("/reviews")
def create_review(review: ReviewCreate) -> dict:
    with get_db() as conn:
        cursor = conn.execute(
            """INSERT INTO reviews (trade_date, followed_plan, mood, lessons, plan_tomorrow)
               VALUES (?, ?, ?, ?, ?)""",
            (review.trade_date, 1 if review.followed_plan else 0,
             review.mood, review.lessons, review.plan_tomorrow),
        )
        review_id = cursor.lastrowid
    return {"id": review_id}


@router.get("/reviews")
def list_reviews(limit: int = 30) -> dict:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM reviews ORDER BY trade_date DESC, id DESC LIMIT ?", (limit,)
        ).fetchall()
    return {"items": [_row_to_review(row) for row in rows]}


def _row_to_trade(row) -> dict:
    return TradeRecord(
        id=row["id"],
        symbol=row["symbol"],
        name=row["name"],
        strategy=row["strategy"],
        buy_date=row["buy_date"],
        buy_price=row["buy_price"],
        sell_date=row["sell_date"],
        sell_price=row["sell_price"],
        position_pct=row["position_pct"],
        return_pct=row["return_pct"],
        note=row["note"] or "",
        created_at=row["created_at"] or "",
    ).model_dump()


def _row_to_review(row) -> dict:
    return ReviewEntry(
        id=row["id"],
        trade_date=row["trade_date"],
        followed_plan=bool(row["followed_plan"]),
        mood=row["mood"] or "",
        lessons=row["lessons"] or "",
        plan_tomorrow=row["plan_tomorrow"] or "",
        created_at=row["created_at"] or "",
    ).model_dump()
