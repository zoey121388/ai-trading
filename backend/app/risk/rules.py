from app.schemas.models import Candidate, MarketSnapshot, TradePlan


def build_trade_plan(candidates: list[Candidate], market: MarketSnapshot) -> TradePlan:
    avg_score = sum(item.score for item in candidates) / len(candidates) if candidates else 0
    stress = market.strong_down_count >= 20 or market.sentiment_score < 45 or market.index_pct_chg < -1.5
    cautious = market.sentiment_score < 65 or market.index_pct_chg < 0

    if stress:
        mode = "只观察"
        max_positions = 0
        allow_new_positions = False
    elif avg_score >= 78 and market.sentiment_score >= 70:
        mode = "可试错"
        max_positions = 3
        allow_new_positions = True
    elif avg_score >= 65 and not cautious:
        mode = "轻仓观察"
        max_positions = 2
        allow_new_positions = True
    else:
        mode = "防守复盘"
        max_positions = 1
        allow_new_positions = False

    return TradePlan(
        market_mode=mode,
        allow_new_positions=allow_new_positions,
        market_score=market.sentiment_score,
        max_positions=max_positions,
        single_position_risk_pct=0.8,
        daily_loss_limit_pct=2.0,
        rules=[
            "先判断市场环境；只观察模式下不新开仓。",
            "不因 AI 解读直接买入，只在触发自己的价格条件后执行。",
            "单票计划亏损不超过账户权益的 0.8%。",
            "当日总亏损达到 2% 后停止新开仓。",
            "候选股高开超过 5% 且无回踩确认时不追。",
            "盘后必须记录买入理由是否与计划一致。",
        ],
    )
