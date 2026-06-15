import React from "react";
import { createRoot } from "react-dom/client";
import { Activity, AlertTriangle, BarChart3, BookOpen, Brain, ChevronDown, ChevronUp, Flame, Plus, RefreshCcw, ShieldCheck, TrendingUp, X } from "lucide-react";
import ReactECharts from "echarts-for-react";
import "./styles.css";

const API_BASE = "http://127.0.0.1:8000";

function App() {
  const [data, setData] = React.useState(null);
  const [error, setError] = React.useState("");
  const [loading, setLoading] = React.useState(true);
  const [page, setPage] = React.useState("dashboard");

  const load = React.useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await fetch(`${API_BASE}/api/dashboard`);
      if (!response.ok) throw new Error(`API ${response.status}`);
      setData(await response.json());
    } catch (err) {
      setError("后端暂时不可用，请确认 FastAPI 已在 8000 端口启动。");
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => { load(); }, [load]);

  if (loading) return <Shell page={page} setPage={setPage}><LoadingState /></Shell>;
  if (error) return <Shell page={page} setPage={setPage}><ErrorState message={error} onRetry={load} /></Shell>;

  return (
    <Shell page={page} setPage={setPage}>
      {page === "dashboard" && <DashboardPage data={data} onRefresh={load} />}
      {page === "candidates" && <CandidatesPage data={data} />}
      {page === "backtest" && <BacktestPage data={data} />}
      {page === "review" && <ReviewPage data={data} />}
    </Shell>
  );
}

function Shell({ children, page, setPage }) {
  const navItems = [
    { id: "dashboard", label: "总览", icon: <Activity size={16} /> },
    { id: "candidates", label: "候选池", icon: <TrendingUp size={16} /> },
    { id: "backtest", label: "策略对比", icon: <BarChart3 size={16} /> },
    { id: "review", label: "复盘", icon: <BookOpen size={16} /> },
  ];
  return (
    <main className="app-shell">
      <aside className="side-nav" aria-label="主导航">
        <div className="brand-mark"><Brain size={20} />AI Quant Lab</div>
        <nav>
          {navItems.map((item) => (
            <a key={item.id} className={page === item.id ? "active" : ""} href={`#${item.id}`} onClick={(e) => { e.preventDefault(); setPage(item.id); }}>
              {item.icon}{item.label}
            </a>
          ))}
        </nav>
      </aside>
      <section className="workspace">{children}</section>
    </main>
  );
}

/* ===== Dashboard Page ===== */
function DashboardPage({ data, onRefresh }) {
  const market = data.market;
  return (
    <>
      <header className="topbar">
        <div>
          <p className="kicker">A 股短线实验台</p>
          <h1>先用数据比较短线风格，再形成自己的纪律。</h1>
          <p className="summary">{market.summary}</p>
        </div>
        <button className="icon-button" onClick={onRefresh} title="刷新数据" aria-label="刷新数据">
          <RefreshCcw size={18} />
        </button>
      </header>

      <section className="metric-grid" aria-label="市场情绪">
        <Metric label="市场情绪" value={`${market.sentiment_score}`} suffix="/100" tone={market.sentiment_score >= 70 ? "good" : market.sentiment_score >= 45 ? "warn" : "bad"} />
        <Metric label="平均涨跌" value={`${market.index_pct_chg}%`} tone={market.index_pct_chg >= 0 ? "good" : "bad"} />
        <Metric label="强涨 / 强跌" value={`${market.strong_up_count} / ${market.strong_down_count}`} suffix=">=9.5%" />
        <Metric label="历史覆盖" value={`${market.history_ready_count}`} suffix={`/${market.stocks.length}`} />
        <Metric label="数据源" value={market.data_source} />
      </section>

      {data.hotBoards && data.hotBoards.length > 0 && (
        <Panel title="热门概念板块" icon={<Flame size={18} />}>
          <div className="board-chips">
            {data.hotBoards.map((b) => (
              <span key={b.name} className={`board-chip ${b.pct_chg >= 0 ? "chip-good" : "chip-bad"}`}>
                {b.name} {b.pct_chg >= 0 ? "+" : ""}{b.pct_chg}%
              </span>
            ))}
          </div>
        </Panel>
      )}

      <section className="two-column">
        <Panel title="短线风格对比" icon={<BarChart3 size={18} />}>
          <StrategyChart items={data.backtests} />
          <div className="strategy-list">
            {data.backtests.map((item) => <StrategyCardCompact key={item.strategy} item={item} />)}
          </div>
        </Panel>

        <Panel title="今日交易计划" icon={<ShieldCheck size={18} />}>
          <div className="plan-head">
            <span className="mode-pill">{data.tradePlan.market_mode}</span>
            <strong>最多 {data.tradePlan.max_positions} 只，单票风险 {data.tradePlan.single_position_risk_pct}%</strong>
          </div>
          <ul className="rule-list">
            {data.tradePlan.rules.map((rule) => <li key={rule}>{rule}</li>)}
          </ul>
        </Panel>
      </section>
    </>
  );
}

/* ===== Candidates Page ===== */
function CandidatesPage({ data }) {
  return (
    <>
      <h1>交易计划池</h1>
      <CandidateTable items={data.candidates} />
    </>
  );
}

/* ===== Backtest Page ===== */
function BacktestPage({ data }) {
  return (
    <>
      <h1>策略对比</h1>
      <StrategySection items={data.backtests} />
    </>
  );
}

/* ===== Review Page ===== */
function ReviewPage({ data }) {
  const [trades, setTrades] = React.useState([]);
  const [reviews, setReviews] = React.useState([]);
  const [stats, setStats] = React.useState([]);
  const [showTradeForm, setShowTradeForm] = React.useState(false);
  const [showReviewForm, setShowReviewForm] = React.useState(false);

  const loadJournal = React.useCallback(() => {
    fetch(`${API_BASE}/api/trades`).then(r => r.json()).then(d => setTrades(d.items || [])).catch(() => {});
    fetch(`${API_BASE}/api/reviews`).then(r => r.json()).then(d => setReviews(d.items || [])).catch(() => {});
    fetch(`${API_BASE}/api/trades/stats`).then(r => r.json()).then(d => setStats(d.items || [])).catch(() => {});
  }, []);

  React.useEffect(() => { loadJournal(); }, [loadJournal]);

  return (
    <>
      <header className="topbar">
        <h1>复盘与记录</h1>
        <div style={{ display: "flex", gap: 8 }}>
          <button className="primary-button" onClick={() => setShowTradeForm(true)}><Plus size={16} /> 记录交易</button>
          <button className="primary-button" onClick={() => setShowReviewForm(true)}><Plus size={16} /> 写复盘</button>
        </div>
      </header>

      {stats.length > 0 && (
        <Panel title="策略执行统计：理论 vs 实际" icon={<BarChart3 size={18} />}>
          <StatsComparison stats={stats} />
        </Panel>
      )}

      <Panel title="盘后复盘问题" icon={<BookOpen size={18} />}>
        <div className="prompt-grid">
          {data.reviewPrompts.map((prompt) => <div className="prompt" key={prompt}>{prompt}</div>)}
        </div>
      </Panel>

      {trades.length > 0 && (
        <Panel title="交易记录" icon={<TrendingUp size={18} />}>
          <TradeList trades={trades} />
        </Panel>
      )}

      {reviews.length > 0 && (
        <Panel title="复盘记录" icon={<BookOpen size={18} />}>
          <ReviewList reviews={reviews} />
        </Panel>
      )}

      {showTradeForm && <TradeFormModal onClose={() => { setShowTradeForm(false); loadJournal(); }} />}
      {showReviewForm && <ReviewFormModal onClose={() => { setShowReviewForm(false); loadJournal(); }} />}
    </>
  );
}

function StatsComparison({ stats }) {
  return (
    <div className="stats-grid">
      {stats.map((s) => (
        <div key={s.strategy} className="stats-card">
          <h3>{s.strategy}</h3>
          <div className="stats-row">
            <div><span>实际胜率</span><strong className={s.win_rate >= 50 ? "rise" : "fall"}>{s.win_rate}%</strong></div>
            <div><span>回测胜率</span><strong>{s.backtest_win_rate != null ? `${s.backtest_win_rate}%` : "-"}</strong></div>
          </div>
          <div className="stats-row">
            <div><span>实际均值</span><strong className={s.avg_return >= 0 ? "rise" : "fall"}>{s.avg_return}%</strong></div>
            <div><span>回测均值</span><strong>{s.backtest_avg_return != null ? `${s.backtest_avg_return}%` : "-"}</strong></div>
          </div>
          <div className="stats-row">
            <div><span>交易次数</span><strong>{s.trade_count}</strong></div>
            <div><span>盈亏比</span><strong>{s.payoff_ratio}</strong></div>
          </div>
        </div>
      ))}
    </div>
  );
}

function TradeList({ trades }) {
  return (
    <div className="table-wrap">
      <table className="event-table">
        <thead>
          <tr><th>日期</th><th>股票</th><th>策略</th><th>买入</th><th>卖出</th><th>盈亏</th><th>仓位</th><th>备注</th></tr>
        </thead>
        <tbody>
          {trades.map((t) => (
            <tr key={t.id}>
              <td>{t.buy_date}</td>
              <td><strong>{t.name}</strong><small>{t.symbol}</small></td>
              <td><span className="style-pill">{t.strategy || "-"}</span></td>
              <td>{t.buy_price}</td>
              <td>{t.sell_price || "-"}</td>
              <td className={t.return_pct != null ? (t.return_pct >= 0 ? "rise" : "fall") : ""}>{t.return_pct != null ? `${t.return_pct}%` : "持仓中"}</td>
              <td>{t.position_pct}%</td>
              <td>{t.note}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function ReviewList({ reviews }) {
  return (
    <div className="review-entries">
      {reviews.map((r) => (
        <div key={r.id} className="review-entry">
          <div className="review-header">
            <strong>{r.trade_date}</strong>
            <span className={`plan-badge ${r.followed_plan ? "badge-good" : "badge-bad"}`}>
              {r.followed_plan ? "遵守计划" : "偏离计划"}
            </span>
            {r.mood && <span className="mood-tag">{r.mood}</span>}
          </div>
          {r.lessons && <p><strong>教训：</strong>{r.lessons}</p>}
          {r.plan_tomorrow && <p><strong>明日计划：</strong>{r.plan_tomorrow}</p>}
        </div>
      ))}
    </div>
  );
}

function TradeFormModal({ onClose }) {
  const [form, setForm] = React.useState({
    symbol: "", name: "", strategy: "", buy_date: new Date().toISOString().slice(0, 10),
    buy_price: "", sell_date: "", sell_price: "", position_pct: "5", note: ""
  });

  const submit = async (e) => {
    e.preventDefault();
    const body = { ...form, buy_price: parseFloat(form.buy_price) || 0, position_pct: parseFloat(form.position_pct) || 5 };
    if (form.sell_price) body.sell_price = parseFloat(form.sell_price);
    if (!form.sell_date) body.sell_date = null;
    await fetch(`${API_BASE}/api/trades`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    onClose();
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content modal-form" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header"><h2>记录交易</h2><button className="icon-button" onClick={onClose}><X size={18} /></button></div>
        <form onSubmit={submit} className="form-grid">
          <label>代码 <input value={form.symbol} onChange={(e) => setForm({ ...form, symbol: e.target.value })} required /></label>
          <label>名称 <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></label>
          <label>策略
            <select value={form.strategy} onChange={(e) => setForm({ ...form, strategy: e.target.value })}>
              <option value="">-</option>
              <option>突破确认</option>
              <option>强势回踩</option>
              <option>1-2日反包</option>
              <option>涨停溢价</option>
              <option>其他</option>
            </select>
          </label>
          <label>买入日期 <input type="date" value={form.buy_date} onChange={(e) => setForm({ ...form, buy_date: e.target.value })} required /></label>
          <label>买入价 <input type="number" step="0.01" value={form.buy_price} onChange={(e) => setForm({ ...form, buy_price: e.target.value })} required /></label>
          <label>卖出日期 <input type="date" value={form.sell_date} onChange={(e) => setForm({ ...form, sell_date: e.target.value })} /></label>
          <label>卖出价 <input type="number" step="0.01" value={form.sell_price} onChange={(e) => setForm({ ...form, sell_price: e.target.value })} /></label>
          <label>仓位% <input type="number" step="1" value={form.position_pct} onChange={(e) => setForm({ ...form, position_pct: e.target.value })} /></label>
          <label className="full-width">备注 <input value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} /></label>
          <button type="submit" className="primary-button full-width">保存</button>
        </form>
      </div>
    </div>
  );
}

function ReviewFormModal({ onClose }) {
  const [form, setForm] = React.useState({
    trade_date: new Date().toISOString().slice(0, 10),
    followed_plan: true, mood: "", lessons: "", plan_tomorrow: ""
  });

  const submit = async (e) => {
    e.preventDefault();
    await fetch(`${API_BASE}/api/reviews`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(form) });
    onClose();
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content modal-form" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header"><h2>写复盘</h2><button className="icon-button" onClick={onClose}><X size={18} /></button></div>
        <form onSubmit={submit} className="form-grid">
          <label>日期 <input type="date" value={form.trade_date} onChange={(e) => setForm({ ...form, trade_date: e.target.value })} required /></label>
          <label>是否遵守计划
            <select value={form.followed_plan ? "yes" : "no"} onChange={(e) => setForm({ ...form, followed_plan: e.target.value === "yes" })}>
              <option value="yes">是</option>
              <option value="no">否</option>
            </select>
          </label>
          <label>盘中情绪
            <select value={form.mood} onChange={(e) => setForm({ ...form, mood: e.target.value })}>
              <option value="">-</option>
              <option>冷静</option>
              <option>焦虑</option>
              <option>冲动</option>
              <option>犹豫</option>
              <option>贪婪</option>
              <option>恐惧</option>
            </select>
          </label>
          <label className="full-width">今日教训 <textarea rows={3} value={form.lessons} onChange={(e) => setForm({ ...form, lessons: e.target.value })} /></label>
          <label className="full-width">明日计划 <textarea rows={2} value={form.plan_tomorrow} onChange={(e) => setForm({ ...form, plan_tomorrow: e.target.value })} /></label>
          <button type="submit" className="primary-button full-width">保存</button>
        </form>
      </div>
    </div>
  );
}

/* ===== Shared Components ===== */
function Metric({ label, value, suffix = "", tone = "" }) {
  return (
    <div className={`metric ${tone}`}>
      <span>{label}</span>
      <strong>{value}<small>{suffix}</small></strong>
    </div>
  );
}

function Panel({ title, icon, children }) {
  return (
    <section className="panel">
      <div className="panel-title">{icon}<h2>{title}</h2></div>
      {children}
    </section>
  );
}

function StrategySection({ items }) {
  const [enhanced, setEnhanced] = React.useState(null);
  const [expandedStrategy, setExpandedStrategy] = React.useState(null);

  React.useEffect(() => {
    fetch(`${API_BASE}/api/backtests/enhanced`)
      .then((r) => r.ok ? r.json() : null)
      .then((d) => d && d.items && d.items.length > 0 ? setEnhanced(d.items) : null)
      .catch(() => null);
  }, []);

  const displayItems = enhanced || items;

  return (
    <>
      <StrategyChart items={displayItems} />
      {enhanced && enhanced[0]?.equity_curve?.length > 0 && (
        <EquityCurveChart items={enhanced} />
      )}
      <div className="strategy-list">
        {displayItems.map((item) => (
          <StrategyCard
            key={item.strategy}
            item={item}
            expanded={expandedStrategy === item.strategy}
            onToggle={() => setExpandedStrategy(expandedStrategy === item.strategy ? null : item.strategy)}
          />
        ))}
      </div>
    </>
  );
}

function StrategyChart({ items }) {
  const option = {
    grid: { top: 20, left: 42, right: 16, bottom: 32 },
    tooltip: { trigger: "axis" },
    xAxis: { type: "category", data: items.map((item) => item.strategy), axisLabel: { color: "#3b4658" } },
    yAxis: { type: "value", axisLabel: { formatter: "{value}%", color: "#3b4658" }, splitLine: { lineStyle: { color: "#e8edf4" } } },
    series: [
      { name: "胜率", type: "bar", data: items.map((item) => item.win_rate), itemStyle: { color: "#3467b7", borderRadius: [4, 4, 0, 0] } },
      { name: "超额收益", type: "line", data: items.map((item) => item.excess_return), itemStyle: { color: "#168b62" }, symbolSize: 8 }
    ]
  };
  return <ReactECharts option={option} style={{ height: 260 }} />;
}

function EquityCurveChart({ items }) {
  const series = items.map((item) => ({
    name: item.strategy,
    type: "line",
    data: item.equity_curve,
    smooth: true,
    showSymbol: false,
    lineStyle: { width: 2 },
  }));
  const maxLen = Math.max(...items.map((i) => i.equity_curve.length));
  const xData = Array.from({ length: maxLen }, (_, i) => i);

  const option = {
    grid: { top: 30, left: 50, right: 16, bottom: 32 },
    tooltip: { trigger: "axis", valueFormatter: (v) => v?.toFixed(2) },
    legend: { top: 4, right: 0, textStyle: { fontSize: 12 } },
    xAxis: { type: "category", data: xData, show: false },
    yAxis: { type: "value", axisLabel: { color: "#3b4658" }, splitLine: { lineStyle: { color: "#e8edf4" } } },
    series,
  };
  return (
    <div style={{ marginBottom: 12 }}>
      <p style={{ fontSize: 13, color: "var(--muted)", margin: "12px 0 4px" }}>策略收益曲线（初始 100）</p>
      <ReactECharts option={option} style={{ height: 220 }} />
    </div>
  );
}

function StrategyCardCompact({ item }) {
  return (
    <article className="strategy-card">
      <h3>{item.strategy}</h3>
      <div className="strategy-numbers">
        <span>胜率 {item.win_rate}%</span>
        <span className={item.excess_return >= 0 ? "chip-good" : "chip-bad"}>超额 {item.excess_return}%</span>
        <span>盈亏比 {item.payoff_ratio}</span>
      </div>
      <p className="note">{item.horizon} · 样本 {item.sample_count}</p>
    </article>
  );
}

function StrategyCard({ item, expanded, onToggle }) {
  return (
    <article className="strategy-card">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div>
          <h3>{item.strategy}</h3>
          <p>{item.horizon} · 样本 {item.sample_count}</p>
        </div>
        {item.events && item.events.length > 0 && (
          <button className="toggle-btn" onClick={onToggle} aria-label="展开信号列表">
            {expanded ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
          </button>
        )}
      </div>
      <div className="strategy-numbers">
        <span>胜率 {item.win_rate}%</span>
        <span>均值 {item.avg_return}%</span>
        <span>基准 {item.benchmark_return}%</span>
        <span className={item.excess_return >= 0 ? "chip-good" : "chip-bad"}>超额 {item.excess_return}%</span>
        <span>中位 {item.median_return}%</span>
        <span>盈亏比 {item.payoff_ratio}</span>
        <span>最差 {item.max_drawdown}%</span>
        {item.max_consecutive_loss != null && <span>连亏 {item.max_consecutive_loss}</span>}
      </div>
      <p className="note">{item.note}</p>
      {expanded && item.events && <EventList events={item.events} />}
    </article>
  );
}

function EventList({ events }) {
  return (
    <div className="event-list">
      <table className="event-table">
        <thead>
          <tr><th>日期</th><th>股票</th><th>买入</th><th>卖出</th><th>退出</th><th>盈亏</th><th>天数</th></tr>
        </thead>
        <tbody>
          {events.slice(-20).reverse().map((e, i) => (
            <tr key={i}>
              <td>{e.date}</td>
              <td>{e.symbol}</td>
              <td>{e.entry_price}</td>
              <td>{e.exit_price}</td>
              <td><span className={`exit-reason exit-${e.exit_reason === "止损" ? "stop" : "normal"}`}>{e.exit_reason}</span></td>
              <td className={e.return_pct >= 0 ? "rise" : "fall"}>{e.return_pct}%</td>
              <td>{e.holding_days}天</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function CandidateTable({ items }) {
  const [selectedSymbol, setSelectedSymbol] = React.useState(null);

  return (
    <>
      {selectedSymbol && (
        <KlineModal symbol={selectedSymbol} onClose={() => setSelectedSymbol(null)} />
      )}
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>分数</th>
              <th>股票</th>
              <th>风格</th>
              <th>涨跌</th>
              <th>板块</th>
              <th>触发条件</th>
              <th>无效条件</th>
              <th>止损</th>
              <th>仓位</th>
              <th>风险</th>
            </tr>
          </thead>
          <tbody>
            {items.map((item) => (
              <tr key={item.symbol} className="candidate-row" onClick={() => setSelectedSymbol(item.symbol)}>
                <td><span className="score">{item.score}</span></td>
                <td><strong>{item.name}</strong><small>{item.symbol}</small></td>
                <td><span className="style-pill">{item.style}</span></td>
                <td className={item.pct_chg >= 0 ? "rise" : "fall"}>{item.pct_chg}%</td>
                <td className="concepts-cell">
                  {item.concepts && item.concepts.length > 0
                    ? item.concepts.slice(0, 2).map((c) => <span key={c} className="concept-tag">{c}</span>)
                    : <small style={{ color: "var(--muted)" }}>-</small>}
                </td>
                <td className="plan-cell">{item.entry_trigger}</td>
                <td className="plan-cell">{item.invalid_condition}</td>
                <td>{item.stop_loss}</td>
                <td>{item.position_pct}%</td>
                <td><span className="risk"><AlertTriangle size={14} />{item.risks[0]}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

function KlineModal({ symbol, onClose }) {
  const [kline, setKline] = React.useState(null);
  const [loading, setLoading] = React.useState(true);

  React.useEffect(() => {
    setLoading(true);
    fetch(`${API_BASE}/api/stock/${symbol}/kline?limit=120`)
      .then((r) => r.ok ? r.json() : null)
      .then((d) => { setKline(d); setLoading(false); })
      .catch(() => setLoading(false));
  }, [symbol]);

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h2>{kline ? `${kline.name} (${kline.symbol})` : symbol}</h2>
          <button className="icon-button" onClick={onClose} aria-label="关闭"><X size={18} /></button>
        </div>
        {loading && <div className="skeleton grid" style={{ height: 400 }} />}
        {!loading && !kline && <p style={{ color: "var(--muted)" }}>暂无该股票的历史数据</p>}
        {!loading && kline && <KlineChart data={kline} />}
      </div>
    </div>
  );
}

function KlineChart({ data }) {
  const dates = data.bars.map((b) => b.date);
  const ohlc = data.bars.map((b) => [b.open, b.close, b.low, b.high]);
  const volumes = data.bars.map((b) => b.volume);
  const ma5 = data.bars.map((b) => b.ma5);
  const ma10 = data.bars.map((b) => b.ma10);
  const ma20 = data.bars.map((b) => b.ma20);

  const markPoints = data.signals.map((s) => ({
    coord: [s.date, data.bars.find((b) => b.date === s.date)?.low * 0.98 || 0],
    value: s.style.charAt(0),
    itemStyle: { color: "#e85d3a" },
  }));

  const volumeColors = data.bars.map((b) => b.close >= b.open ? "#c23531" : "#2f9e44");

  const option = {
    animation: false,
    tooltip: { trigger: "axis", axisPointer: { type: "cross" } },
    legend: { data: ["K线", "MA5", "MA10", "MA20"], top: 0, right: 0, textStyle: { fontSize: 11 } },
    grid: [
      { left: 56, right: 16, top: 40, height: "55%" },
      { left: 56, right: 16, top: "73%", height: "18%" },
    ],
    xAxis: [
      { type: "category", data: dates, gridIndex: 0, axisLabel: { show: false }, axisTick: { show: false } },
      { type: "category", data: dates, gridIndex: 1, axisLabel: { fontSize: 10, color: "#999" } },
    ],
    yAxis: [
      { scale: true, gridIndex: 0, splitLine: { lineStyle: { color: "#f0f2f5" } } },
      { scale: true, gridIndex: 1, splitLine: { show: false }, axisLabel: { show: false } },
    ],
    dataZoom: [
      { type: "inside", xAxisIndex: [0, 1], start: 50, end: 100 },
    ],
    series: [
      {
        name: "K线",
        type: "candlestick",
        data: ohlc,
        xAxisIndex: 0,
        yAxisIndex: 0,
        itemStyle: { color: "#c23531", color0: "#2f9e44", borderColor: "#c23531", borderColor0: "#2f9e44" },
        markPoint: markPoints.length > 0 ? { data: markPoints, symbol: "triangle", symbolSize: 10, label: { fontSize: 9 } } : undefined,
      },
      { name: "MA5", type: "line", data: ma5, smooth: true, lineStyle: { width: 1.2 }, showSymbol: false, xAxisIndex: 0, yAxisIndex: 0 },
      { name: "MA10", type: "line", data: ma10, smooth: true, lineStyle: { width: 1.2 }, showSymbol: false, xAxisIndex: 0, yAxisIndex: 0 },
      { name: "MA20", type: "line", data: ma20, smooth: true, lineStyle: { width: 1.2 }, showSymbol: false, xAxisIndex: 0, yAxisIndex: 0 },
      {
        name: "成交量",
        type: "bar",
        data: volumes.map((v, i) => ({ value: v, itemStyle: { color: volumeColors[i] } })),
        xAxisIndex: 1,
        yAxisIndex: 1,
      },
    ],
  };

  return (
    <div>
      <ReactECharts option={option} style={{ height: 460 }} />
      {data.signals.length > 0 && (
        <div className="signal-summary">
          <p style={{ fontSize: 13, fontWeight: 700, marginBottom: 6 }}>近期信号</p>
          <div className="signal-list">
            {data.signals.slice(-8).reverse().map((s, i) => (
              <span key={i} className="signal-tag">{s.date} · {s.style} · {s.score}分</span>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function LoadingState() {
  return (
    <div className="state">
      <div className="skeleton title" />
      <div className="skeleton line" />
      <div className="skeleton grid" />
    </div>
  );
}

function ErrorState({ message, onRetry }) {
  return (
    <div className="state error-state">
      <AlertTriangle size={28} />
      <h1>连接后端失败</h1>
      <p>{message}</p>
      <button className="primary-button" onClick={onRetry}>重新连接</button>
    </div>
  );
}

createRoot(document.getElementById("root")).render(<App />);
