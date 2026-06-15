from app.data.limitup import get_limit_up_pool
from app.schemas.models import Candidate, StockBar

_limit_up_cache: dict[str, dict] | None = None


def select_candidates(stocks: list[StockBar]) -> list[Candidate]:
    global _limit_up_cache
    if _limit_up_cache is None:
        try:
            _limit_up_cache = get_limit_up_pool()
        except Exception:
            _limit_up_cache = {}

    candidates: list[Candidate] = []
    for stock in stocks:
        if stock.is_st or stock.amount < 3 or not stock.history_ready:
            continue
        styles = [
            _breakout(stock),
            _pullback(stock),
            _reversal(stock),
            _limit_up_premium(stock, _limit_up_cache),
        ]
        for item in styles:
            if item:
                candidates.append(item)
                break
    return sorted(candidates, key=lambda item: item.score, reverse=True)[:30]


def _breakout(stock: StockBar) -> Candidate | None:
    checks = [
        stock.close > stock.ma5 > stock.ma10,
        stock.close >= stock.high_20d * 0.96,
        stock.volume_ratio >= 1.4,
        stock.pct_5d >= 5,
        stock.turnover >= 2,
    ]
    if sum(checks) < 4:
        return None
    score = 58 + sum(checks) * 7 + min(12, int(stock.pct_20d / 3))
    return _candidate(
        stock,
        "突破确认",
        min(score, 95),
        [
            "价格处于短期均线上方",
            "接近或突破 20 日高点区域",
            "量比显示资金关注度提升",
        ],
        f"放量站上 20 日高点附近，参考价 {round(stock.high_20d * 0.995, 2)}；若高开超过 5%，等待回落承接。",
        f"收盘跌回 5 日线下方，或放量冲高后跌破昨日收盘价。",
        "1-2 天",
        "放量站稳前高后再观察，避免缩量追高。",
    )


def _pullback(stock: StockBar) -> Candidate | None:
    near_ma5 = abs(stock.close - stock.ma5) / stock.close <= 0.025
    checks = [
        stock.pct_20d >= 12,
        near_ma5,
        stock.close > stock.ma20,
        stock.pct_chg > -3,
        stock.volume_ratio <= 2.2,
    ]
    if sum(checks) < 4:
        return None
    score = 56 + sum(checks) * 7 + min(10, int(stock.pct_20d / 4))
    return _candidate(
        stock,
        "强势回踩",
        min(score, 92),
        [
            "20 日趋势保持向上",
            "价格回到 5 日线附近",
            "回踩未出现明显放量杀跌",
        ],
        f"缩量回踩后重新站上 5 日线，参考价 {round(stock.ma5 * 1.005, 2)}；不追快速拉升。",
        f"跌破 5 日线且无法快速收回，或跌破 20 日趋势线 {round(stock.ma20, 2)}。",
        "3-5 天",
        "只观察缩量企稳后的转强，跌破 5 日线要退出观察。",
    )


def _reversal(stock: StockBar) -> Candidate | None:
    checks = [
        stock.pct_chg >= 4,
        stock.volume_ratio >= 1.8,
        stock.close > stock.ma10,
        stock.pct_5d >= 3,
        stock.turnover >= 4,
    ]
    if sum(checks) < 4:
        return None
    score = 54 + sum(checks) * 7 + min(10, int(stock.turnover))
    return _candidate(
        stock,
        "1-2日反包",
        min(score, 90),
        [
            "当日涨幅较强",
            "成交活跃度提升",
            "价格重新站回短期均线",
        ],
        f"次日继续强于昨日收盘，且成交额维持活跃；弱开不快速翻红则放弃。",
        "次日不能延续强势，或盘中跌破昨日实体中位。",
        "1-2 天",
        "次日不能继续转强时不恋战，优先保护本金。",
    )


def _limit_up_premium(stock: StockBar, limit_up_pool: dict[str, dict]) -> Candidate | None:
    info = limit_up_pool.get(stock.symbol)
    if not info:
        return None
    days = info.get("days", 1)
    if days < 1:
        return None
    if stock.pct_chg < 9.5:
        return None

    checks = [
        days >= 2,
        stock.turnover >= 3,
        stock.amount >= 5,
        stock.volume_ratio >= 1.2,
    ]
    score = 52 + days * 8 + sum(checks) * 5 + min(8, int(stock.turnover / 2))
    if score < 60:
        return None

    reason_text = info.get("reason", "")
    reasons = [
        f"当日涨停，连板 {days} 天",
        f"换手 {stock.turnover}% 显示筹码交换充分",
    ]
    if reason_text:
        reasons.append(f"涨停原因：{reason_text}")

    return _candidate(
        stock,
        "涨停溢价",
        min(score, 92),
        reasons,
        f"次日集合竞价高开 1-3% 可关注，高开超 5% 不追；若低开快速翻红可确认。",
        "次日低开且 15 分钟内无法翻红；或高开后快速回落破昨收。",
        "1 天",
        f"连板 {days} 天，关注封单量和板块跟风情况。高位连板风险极大，严格止损。",
    )


def _candidate(
    stock: StockBar,
    style: str,
    score: int,
    reasons: list[str],
    entry_trigger: str,
    invalid_condition: str,
    holding_period: str,
    observe: str,
) -> Candidate:
    risks = []
    if stock.pct_20d >= 30:
        risks.append("20 日涨幅较高，追高风险上升")
    if stock.turnover >= 10:
        risks.append("换手偏高，分歧较大")
    if stock.pct_chg >= 8:
        risks.append("当日涨幅过大，次日波动可能放大")
    if stock.volume_ratio < 1:
        risks.append("量能不足，确认度偏弱")
    if stock.limit_up_recent:
        risks.append("近期有涨停，追高需谨慎")
    if not risks:
        risks.append("暂无极端风险，但仍需等待买点确认")

    return Candidate(
        symbol=stock.symbol,
        name=stock.name,
        style=style,
        score=score,
        action="等待触发",
        close=stock.close,
        pct_chg=stock.pct_chg,
        turnover=stock.turnover,
        reasons=reasons,
        risks=risks,
        entry_trigger=entry_trigger,
        invalid_condition=invalid_condition,
        stop_loss=round(min(stock.ma5, stock.close * 0.965), 2),
        position_pct=_position_pct(score, risks),
        holding_period=holding_period,
        observe=observe,
    )


def _position_pct(score: int, risks: list[str]) -> float:
    if score >= 92 and len(risks) <= 1:
        return 12
    if score >= 88:
        return 8
    return 5
