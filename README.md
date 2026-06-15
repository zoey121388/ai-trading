# A-Share Short AI Lab

本地 A 股短线 AI 决策辅助台。第一版聚焦日线数据、规则选股、基础回测、风险标签和 AI 解读占位，帮助你比较不同短线风格是否适合自己。

## What It Does

- 生成今日市场情绪摘要
- 用多种短线风格筛选候选股
- 给每只候选股标注入选原因和风险
- 对策略做基础回测摘要
- 提供交易计划和盘后复盘结构

## Documentation

- [使用说明](docs/使用说明.md)：逐页说明每个板块展示什么、数据从哪里来、使用什么计算逻辑。

## Run Locally

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

```bash
cd frontend
npm install
npm run dev -- --host 127.0.0.1
```

前端默认连接 `http://127.0.0.1:8000`。

## Data Notes

后端会优先尝试使用 AKShare。实时行情先试东方财富接口，再试新浪接口；历史日线使用 `stock_zh_a_hist` 拉取前复权日线并缓存到 `data/hist_cache/`。页面默认会尝试增强成交额前 200 只股票；接口失败或网络异常时，会使用内置样例数据，保证产品流程可以继续运行。分钟线会作为下一阶段能力接入。

## Warm Historical Cache

首次扩大历史覆盖时，可以先预热成交额靠前股票的日线缓存：

```bash
cd backend
source .venv/bin/activate
python scripts/warm_history.py --limit 200
```

如果当天接口临时失败较多，可以稍后重试：

```bash
python scripts/warm_history.py --limit 200 --force-retry
```
