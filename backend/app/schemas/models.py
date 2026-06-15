from pydantic import BaseModel, Field


class StockBar(BaseModel):
    symbol: str
    name: str
    board: str
    close: float
    pct_chg: float
    turnover: float
    amount: float
    volume_ratio: float
    ma5: float
    ma10: float
    ma20: float
    high_20d: float
    low_20d: float
    pct_5d: float
    pct_20d: float
    limit_up_recent: bool = False
    is_st: bool = False
    history_ready: bool = False


class MarketSnapshot(BaseModel):
    trade_date: str
    data_source: str
    index_pct_chg: float
    strong_up_count: int
    strong_down_count: int
    history_ready_count: int = 0
    strongest_boards: list[str]
    sentiment_score: int = Field(ge=0, le=100)
    summary: str
    stocks: list[StockBar]


class Candidate(BaseModel):
    symbol: str
    name: str
    style: str
    score: int = Field(ge=0, le=100)
    action: str
    close: float
    pct_chg: float
    turnover: float
    reasons: list[str]
    risks: list[str]
    entry_trigger: str
    invalid_condition: str
    stop_loss: float
    position_pct: float
    holding_period: str
    observe: str


class BacktestResult(BaseModel):
    strategy: str
    horizon: str
    sample_count: int
    win_rate: float
    avg_return: float
    benchmark_return: float = 0
    excess_return: float = 0
    median_return: float = 0
    payoff_ratio: float = 0
    max_drawdown: float
    note: str


class TradePlan(BaseModel):
    market_mode: str
    allow_new_positions: bool
    market_score: int = Field(ge=0, le=100)
    max_positions: int
    single_position_risk_pct: float
    daily_loss_limit_pct: float
    rules: list[str]


class KlineBar(BaseModel):
    date: str
    open: float
    close: float
    high: float
    low: float
    volume: float
    amount: float
    pct_chg: float
    turnover: float
    ma5: float | None = None
    ma10: float | None = None
    ma20: float | None = None


class SignalEvent(BaseModel):
    date: str
    style: str
    score: int


class KlineResponse(BaseModel):
    symbol: str
    name: str
    bars: list[KlineBar]
    signals: list[SignalEvent]
    high_20d: float | None = None
    low_20d: float | None = None


class BacktestEvent(BaseModel):
    date: str
    symbol: str
    entry_price: float
    exit_price: float
    exit_date: str
    exit_reason: str
    return_pct: float
    holding_days: int


class EnhancedBacktestResult(BaseModel):
    strategy: str
    horizon: str
    sample_count: int
    win_rate: float
    avg_return: float
    benchmark_return: float = 0
    excess_return: float = 0
    median_return: float = 0
    payoff_ratio: float = 0
    max_drawdown: float
    max_consecutive_loss: int = 0
    equity_curve: list[float] = []
    events: list[BacktestEvent] = []
    note: str


class TradeCreate(BaseModel):
    symbol: str
    name: str = ""
    strategy: str = ""
    buy_date: str
    buy_price: float
    sell_date: str | None = None
    sell_price: float | None = None
    position_pct: float = 5
    note: str = ""


class TradeRecord(BaseModel):
    id: int
    symbol: str
    name: str
    strategy: str
    buy_date: str
    buy_price: float
    sell_date: str | None = None
    sell_price: float | None = None
    position_pct: float
    return_pct: float | None = None
    note: str
    created_at: str


class ReviewCreate(BaseModel):
    trade_date: str
    followed_plan: bool = True
    mood: str = ""
    lessons: str = ""
    plan_tomorrow: str = ""


class ReviewEntry(BaseModel):
    id: int
    trade_date: str
    followed_plan: bool
    mood: str
    lessons: str
    plan_tomorrow: str
    created_at: str


class StrategyStats(BaseModel):
    strategy: str
    trade_count: int
    win_rate: float
    avg_return: float
    payoff_ratio: float
    backtest_win_rate: float | None = None
    backtest_avg_return: float | None = None
