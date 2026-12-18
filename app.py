bash -lc mkdir -p /mnt/data/grokbot/grok-bot-trader/{src/grok_trader/agents,src/grok_trader/broker,bots,routines,scripts,tests,docs} && cat > /mnt/data/grokbot/grok-bot-trader/pyproject.toml <<'EOF'
[build-system]
requires = ["setuptools>=68", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "grok-bot-trader"
version = "0.1.0"
description = "A safety-first, paper-only multi-agent XAUUSD trading research desk"
requires-python = ">=3.10"
dependencies = ["PyYAML>=6.0", "pandas>=2.0", "numpy>=1.24"]

[project.optional-dependencies]
mt5 = ["MetaTrader5>=5.0.45"]
dev = ["pytest>=8.0"]

[project.scripts]
gbt = "grok_trader.cli:main"

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
pythonpath = ["src"]
testpaths = ["tests"]
EOF
cat > /mnt/data/grokbot/grok-bot-trader/README.md <<'EOF'
# Grok Bot Trader — XAUUSD edition

A safety-first, multi-agent **research and paper-trading** desk for XAUUSD. Seven independent agents inspect the latest candle data, then a Chief of Staff combines their views into BUY / SELL / HOLD. It can run on a schedule and keeps a local journal.

> **Important:** This project is paper-only. It does not place live orders, connect to a funded account, or promise profits. It is not financial advice. Validate signals on historical and demo data before considering any real-money use. Never remove the risk controls casually.

## Quick start

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -e .[dev]
cp desk.example.yaml desk.yaml
# Put candle data in data/XAUUSD_M5.csv (see docs/DATA_FORMAT.md)
gbt once --config desk.yaml
gbt run --config desk.yaml
```

If you do not have data yet, create a sample CSV with `gbt sample-data` and run `gbt once`. Sample data is synthetic and is only for checking that the software runs.

## Commands

- `gbt sample-data` — create synthetic candles in `data/XAUUSD_M5.csv`.
- `gbt once` — analyze the latest candles once and append a journal entry.
- `gbt run` — repeat on the configured interval (default 5 minutes).
- `gbt status` — show kill-switch state and recent journal entries.
- `gbt stop` — activate the kill switch; scheduled analysis stops opening paper positions.
- `gbt resume` — clear the kill switch (manual action).

## Data source

The default data adapter reads a CSV file. This makes the bot broker-independent and avoids storing broker passwords. Export XAUUSD M5 candles from your MetaTrader platform and save columns `time,open,high,low,close,volume` to the configured CSV path. Timestamps should be ISO-8601. Do not upload account credentials into this project.

## Safety model

- Paper broker only; no live-order method exists.
- One open paper position at a time.
- Risk per trade and daily loss limits are configurable.
- Stop-loss distance is ATR-based; position sizing is capped by risk budget.
- A persistent kill switch blocks new paper entries.
- Insufficient data, stale data, or conflicting agent votes result in HOLD.

See `docs/ARCHITECTURE.md` and `docs/DATA_FORMAT.md`.
EOF
cat > /mnt/data/grokbot/grok-bot-trader/desk.example.yaml <<'EOF'
market:
  symbol: XAUUSD
  timeframe: M5
  csv_path: data/XAUUSD_M5.csv
  max_data_age_minutes: 20
  min_candles: 80
strategy:
  fast_ema: 9
  slow_ema: 21
  rsi_period: 14
  atr_period: 14
  rsi_buy_min: 52
  rsi_sell_max: 48
  min_vote_fraction: 0.60
  stop_atr_multiple: 1.5
  take_profit_r_multiple: 2.0
risk:
  paper_equity: 100.0
  risk_per_trade_pct: 0.5
  max_daily_loss_pct: 2.0
  max_position_units: 1.0
  max_spread_price: 0.80
scheduler:
  interval_seconds: 300
  journal_path: state/trade_journal.jsonl
  state_path: state/state.json
EOF
cat > /mnt/data/grokbot/grok-bot-trader/GROKBOT.md <<'EOF'
# Grok Bot operating playbook

1. Read `desk.yaml`; never infer missing settings.
2. Read candle data and validate schema, minimum history, timestamp freshness, and OHLC consistency.
3. Run the six specialist agents concurrently. Each returns BUY, SELL, or HOLD plus a short rationale.
4. Chief of Staff requires a configured fraction of valid votes to agree. Otherwise return HOLD.
5. Risk agent vetoes entries when the kill switch is active, daily loss limit is reached, spread is too wide, or stop distance/data is invalid.
6. The paper broker records simulated positions only. Never implement live order placement in this project.
7. Append every analysis to the JSONL journal, including HOLD and veto outcomes.
8. On errors, fail closed: log the error and do not open a position.
EOF
cat > /mnt/data/grokbot/grok-bot-trader/src/grok_trader/__init__.py <<'EOF'
__version__ = "0.1.0"
EOF
cat > /mnt/data/grokbot/grok-bot-trader/src/grok_trader/config.py <<'EOF'
from pathlib import Path
import yaml


def load_config(path: str | Path) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    required = {"market", "strategy", "risk", "scheduler"}
    missing = required - cfg.keys()
    if missing:
        raise ValueError(f"Missing config sections: {sorted(missing)}")
    return cfg
EOF
cat > /mnt/data/grokbot/grok-bot-trader/src/grok_trader/indicators.py <<'EOF'
import numpy as np
import pandas as pd

REQUIRED = {"time", "open", "high", "low", "close", "volume"}


def validate_candles(df: pd.DataFrame, min_candles: int) -> pd.DataFrame:
    missing = REQUIRED - set(df.columns)
    if missing:
        raise ValueError(f"Missing candle columns: {sorted(missing)}")
    if len(df) < min_candles:
        raise ValueError(f"Need at least {min_candles} candles; received {len(df)}")
    out = df.copy()
    out["time"] = pd.to_datetime(out["time"], utc=True, errors="coerce")
    for c in ["open", "high", "low", "close", "volume"]:
        out[c] = pd.to_numeric(out[c], errors="coerce")
    out = out.dropna(subset=list(REQUIRED)).sort_values("time").reset_index(drop=True)
    if len(out) < min_candles:
        raise ValueError("Not enough valid candles after cleaning")
    if (out[["open", "high", "low", "close"]] <= 0).any().any():
        raise ValueError("OHLC prices must be positive")
    if (out["high"] < out[["open", "low", "close"]].max(axis=1)).any():
        raise ValueError("Invalid candle: high is below another OHLC value")
    if (out["low"] > out[["open", "high", "close"]].min(axis=1)).any():
        raise ValueError("Invalid candle: low is above another OHLC value")
    return out


def enrich(df: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    x = df.copy()
    s = cfg["strategy"]
    x["ema_fast"] = x.close.ewm(span=int(s["fast_ema"]), adjust=False).mean()
    x["ema_slow"] = x.close.ewm(span=int(s["slow_ema"]), adjust=False).mean()
    delta = x.close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1/int(s["rsi_period"]), adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1/int(s["rsi_period"]), adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    x["rsi"] = (100 - 100 / (1 + rs)).fillna(50)
    prev = x.close.shift(1)
    tr = pd.concat([(x.high-x.low), (x.high-prev).abs(), (x.low-prev).abs()], axis=1).max(axis=1)
    x["atr"] = tr.ewm(alpha=1/int(s["atr_period"]), adjust=False).mean()
    x["return"] = x.close.pct_change().fillna(0)
    return x
EOF
cat > /mnt/data/grokbot/grok-bot-trader/src/grok_trader/state.py <<'EOF'
import json
from pathlib import Path
from datetime import datetime, timezone

class StateStore:
    def __init__(self, path: str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def read(self) -> dict:
        if not self.path.exists():
            return {"kill_switch": False, "daily_pnl": 0.0, "daily_date": datetime.now(timezone.utc).date().isoformat()}
        return json.loads(self.path.read_text(encoding="utf-8"))

    def write(self, state: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def set_kill(self, enabled: bool) -> dict:
        s = self.read(); s["kill_switch"] = enabled; self.write(s); return s

class Journal:
    def __init__(self, path: str):
        self.path = Path(path); self.path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, item: dict) -> None:
        item = {"logged_at": datetime.now(timezone.utc).isoformat(), **item}
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(item, default=str) + "\n")

    def recent(self, limit: int = 10) -> list[dict]:
        if not self.path.exists(): return []
        lines = self.path.read_text(encoding="utf-8").splitlines()[-limit:]
        return [json.loads(x) for x in lines if x.strip()]
EOF
cat > /mnt/data/grokbot/grok-bot-trader/src/grok_trader/broker/paper.py <<'EOF'
from dataclasses import dataclass, asdict
from datetime import datetime, timezone

@dataclass
class PaperPosition:
    side: str
    entry: float
    stop: float
    target: float
    units: float
    opened_at: str

class PaperBroker:
    """Local simulator only. Intentionally has no live-order functionality."""
    def __init__(self, equity: float):
        self.equity = float(equity)
        self.position: PaperPosition | None = None

    def open_position(self, side: str, entry: float, stop: float, target: float, units: float) -> dict:
        if self.position is not None:
            return {"status": "rejected", "reason": "position_already_open"}
        if side not in {"BUY", "SELL"} or units <= 0:
            return {"status": "rejected", "reason": "invalid_order"}
        self.position = PaperPosition(side, entry, stop, target, units, datetime.now(timezone.utc).isoformat())
        return {"status": "paper_opened", "position": asdict(self.position)}
EOF
cat > /mnt/data/grokbot/grok-bot-trader/src/grok_trader/broker/__init__.py <<'EOF'
from .paper import PaperBroker
EOF
cat > /mnt/data/grokbot/grok-bot-trader/src/grok_trader/agents/base.py <<'EOF'
from dataclasses import dataclass

@dataclass
class Vote:
    agent: str
    action: str
    confidence: float
    rationale: str

class BaseAgent:
    name = "base"
    def vote(self, row, history, cfg) -> Vote:
        raise NotImplementedError
EOF
cat > /mnt/data/grokbot/grok-bot-trader/src/grok_trader/agents/specialists.py <<'EOF'
from .base import BaseAgent, Vote

class TrendAgent(BaseAgent):
    name = "trend"
    def vote(self, r, h, c):
        if r.ema_fast > r.ema_slow: a, why = "BUY", "Fast EMA is above slow EMA"
        elif r.ema_fast < r.ema_slow: a, why = "SELL", "Fast EMA is below slow EMA"
        else: a, why = "HOLD", "EMAs are equal"
        return Vote(self.name, a, .70, why)

class MomentumAgent(BaseAgent):
    name = "momentum"
    def vote(self, r, h, c):
        s=c["strategy"]
        if r.rsi >= float(s["rsi_buy_min"]): a="BUY"
        elif r.rsi <= float(s["rsi_sell_max"]): a="SELL"
        else: a="HOLD"
        return Vote(self.name,a,.65,f"RSI is {r.rsi:.1f}")

class VolatilityAgent(BaseAgent):
    name = "volatility"
    def vote(self, r, h, c):
        if r.atr <= 0: a="HOLD"; why="ATR unavailable"
        elif r.atr / r.close > .01: a="HOLD"; why="Volatility is unusually high (>1% ATR/price)"
        else: a="BUY" if r.close >= r.open else "SELL"; why=f"Candle direction with ATR {r.atr:.3f}"
        return Vote(self.name,a,.55,why)

class StructureAgent(BaseAgent):
    name = "structure"
    def vote(self, r, h, c):
        prior=h.iloc[-6:-1]
        if r.close > prior.high.max(): a="BUY"; why="Close broke above recent five-candle high"
        elif r.close < prior.low.min(): a="SELL"; why="Close broke below recent five-candle low"
        else: a="HOLD"; why="No five-candle range breakout"
        return Vote(self.name,a,.60,why)

class CandleAgent(BaseAgent):
    name = "candle"
    def vote(self, r, h, c):
        body=abs(r.close-r.open); span=max(r.high-r.low,1e-9)
        if body/span < .15: a="HOLD"; why="Small candle body / indecision"
        else: a="BUY" if r.close>r.open else "SELL"; why="Latest candle body direction"
        return Vote(self.name,a,.55,why)

class MeanReversionAgent(BaseAgent):
    name = "mean_reversion"
    def vote(self, r, h, c):
        if r.rsi >= 72: a="SELL"; why="RSI indicates overbought conditions"
        elif r.rsi <= 28: a="BUY"; why="RSI indicates oversold conditions"
        else: a="HOLD"; why="No extreme RSI reading"
        return Vote(self.name,a,.60,why)
EOF
cat > /mnt/data/grokbot/grok-bot-trader/src/grok_trader/agents/__init__.py <<'EOF'
from concurrent.futures import ThreadPoolExecutor
from .specialists import TrendAgent, MomentumAgent, VolatilityAgent, StructureAgent, CandleAgent, MeanReversionAgent

AGENTS = [TrendAgent(), MomentumAgent(), VolatilityAgent(), StructureAgent(), CandleAgent(), MeanReversionAgent()]

def run_agents(row, history, cfg):
    with ThreadPoolExecutor(max_workers=len(AGENTS)) as pool:
        return list(pool.map(lambda agent: agent.vote(row, history, cfg), AGENTS))
EOF
cat > /mnt/data/grokbot/grok-bot-trader/src/grok_trader/agents/chief_of_staff.py <<'EOF'
from collections import Counter

def decide(votes, min_fraction: float):
    valid=[v for v in votes if v.action in {"BUY","SELL","HOLD"}]
    counts=Counter(v.action for v in valid)
    if not valid: return "HOLD", "No valid agent votes", counts
    action,n=counts.most_common(1)[0]
    if action == "HOLD" or n/len(valid) < min_fraction:
        return "HOLD", "No sufficiently strong directional consensus", counts
    return action, f"Consensus: {n}/{len(valid)} agents voted {action}", counts
EOF
cat > /mnt/data/grokbot/grok-bot-trader/src/grok_trader/supervisor.py <<'EOF'
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import pandas as pd
from .indicators import validate_candles, enrich
from .agents import run_agents
from .agents.chief_of_staff import decide
from .broker import PaperBroker
from .state import StateStore, Journal

class Supervisor:
    def __init__(self, cfg):
        self.cfg=cfg
        self.state=StateStore(cfg["scheduler"]["state_path"])
        self.journal=Journal(cfg["scheduler"]["journal_path"])
        self.broker=PaperBroker(cfg["risk"]["paper_equity"])

    def run_once(self):
        try:
            raw=pd.read_csv(self.cfg["market"]["csv_path"])
            candles=validate_candles(raw,int(self.cfg["market"]["min_candles"]))
            last_time=candles.time.iloc[-1]
            age=(datetime.now(timezone.utc)-last_time.to_pydatetime()).total_seconds()/60
            if age > float(self.cfg["market"]["max_data_age_minutes"]):
                raise ValueError(f"Latest candle is stale ({age:.1f} minutes old)")
            data=enrich(candles,self.cfg)
            row=data.iloc[-1]; votes=run_agents(row,data,self.cfg)
            action,reason,counts=decide(votes,float(self.cfg["strategy"]["min_vote_fraction"]))
            state=self.state.read(); risk=self.cfg["risk"]
            if state.get("kill_switch"): action="HOLD"; reason="Kill switch is active"
            daily_limit=float(risk["paper_equity"])*float(risk["max_daily_loss_pct"])/100
            if float(state.get("daily_pnl",0)) <= -daily_limit: action="HOLD"; reason="Daily paper loss limit reached"
            spread=float(row.high-row.low)
            if spread > float(risk["max_spread_price"]): action="HOLD"; reason="Latest candle range exceeds configured spread/volatility guard"
            order={"status":"no_trade"}
            if action in {"BUY","SELL"} and self.broker.position is None:
                stop_dist=float(row.atr)*float(self.cfg["strategy"]["stop_atr_multiple"])
                if stop_dist <= 0: action="HOLD"; reason="Invalid stop distance"
                else:
                    risk_cash=float(risk["paper_equity"])*float(risk["risk_per_trade_pct"])/100
                    units=min(risk_cash/stop_dist,float(risk["max_position_units"]))
                    entry=float(row.close)
                    stop=entry-stop_dist if action=="BUY" else entry+stop_dist
                    target=entry+stop_dist*float(self.cfg["strategy"]["take_profit_r_multiple"])*(1 if action=="BUY" else -1)
                    order=self.broker.open_position(action,entry,stop,target,units)
            result={"symbol":self.cfg["market"]["symbol"],"timeframe":self.cfg["market"]["timeframe"],"candle_time":str(row.time),"price":float(row.close),"action":action,"reason":reason,"votes":[v.__dict__ for v in votes],"vote_counts":dict(counts),"order":order,"kill_switch":bool(state.get("kill_switch"))}
            self.journal.append(result)
            return result
        except Exception as exc:
            result={"action":"HOLD","reason":"Fail-closed error: "+str(exc),"order":{"status":"not_sent"}}
            self.journal.append(result)
            return result

    def run_forever(self):
        interval=int(self.cfg["scheduler"]["interval_seconds"])
        while True:
            print(self.run_once(),flush=True)
            time.sleep(max(10,interval))
EOF
cat > /mnt/data/grokbot/grok-bot-trader/src/grok_trader/cli.py <<'EOF'
import argparse, json
from pathlib import Path
import numpy as np
import pandas as pd
from datetime import datetime, timezone, timedelta
from .config import load_config
from .supervisor import Supervisor
from .state import StateStore, Journal

def sample_data(path):
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    rng=np.random.default_rng(7); n=150
    steps=rng.normal(.02,.35,n); close=2650+np.cumsum(steps)
    op=np.r_[close[0],close[:-1]]; wiggle=rng.uniform(.08,.35,n)
    df=pd.DataFrame({"time":[(datetime.now(timezone.utc)-timedelta(minutes=5*(n-i-1))).isoformat() for i in range(n)],"open":op,"high":np.maximum(op,close)+wiggle,"low":np.minimum(op,close)-wiggle,"close":close,"volume":rng.integers(50,500,n)})
    df.to_csv(path,index=False); print(f"Created synthetic sample data: {path}")

def main():
    p=argparse.ArgumentParser(prog="gbt",description="Grok Bot Trader — paper-only XAUUSD desk")
    sub=p.add_subparsers(dest="cmd",required=True)
    for name in ["once","run","status","stop","resume","sample-data"]:
        sp=sub.add_parser(name)
        sp.add_argument("--config",default="desk.yaml")
    args=p.parse_args(); cfg=load_config(args.config)
    if args.cmd=="sample-data": sample_data(cfg["market"]["csv_path"]); return
    state=StateStore(cfg["scheduler"]["state_path"]); journal=Journal(cfg["scheduler"]["journal_path"])
    if args.cmd=="stop": state.set_kill(True); print("Kill switch ACTIVE. No new paper entries."); return
    if args.cmd=="resume": state.set_kill(False); print("Kill switch cleared."); return
    if args.cmd=="status": print(json.dumps({"state":state.read(),"recent":journal.recent(5)},indent=2)); return
    desk=Supervisor(cfg)
    if args.cmd=="once": print(json.dumps(desk.run_once(),indent=2)); return
    if args.cmd=="run": desk.run_forever()

if __name__=="__main__": main()
EOF
cat > /mnt/data/grokbot/grok-bot-trader/tests/test_core.py <<'EOF'
import pandas as pd
import pytest
from grok_trader.indicators import validate_candles
from grok_trader.agents.chief_of_staff import decide
from grok_trader.agents.base import Vote
from grok_trader.broker.paper import PaperBroker

def candles(n=4):
    return pd.DataFrame({"time":pd.date_range("2026-01-01",periods=n,freq="5min",tz="UTC"),"open":[10]*n,"high":[11]*n,"low":[9]*n,"close":[10]*n,"volume":[1]*n})

def test_validate():
    assert len(validate_candles(candles(),4))==4

def test_missing_column():
    with pytest.raises(ValueError): validate_candles(candles().drop(columns="volume"),4)

def test_consensus():
    votes=[Vote("a","BUY",.7,"x"),Vote("b","BUY",.7,"x"),Vote("c","SELL",.7,"x")]
    assert decide(votes,.6)[0]=="BUY"

def test_no_consensus():
    votes=[Vote("a","BUY",.7,"x"),Vote("b","SELL",.7,"x"),Vote("c","HOLD",.7,"x")]
    assert decide(votes,.6)[0]=="HOLD"

def test_paper_broker_one_position():
    b=PaperBroker(100)
    assert b.open_position("BUY",10,9,12,.1)["status"]=="paper_opened"
    assert b.open_position("SELL",10,11,8,.1)["status"]=="rejected"
EOF
cat > /mnt/data/grokbot/grok-bot-trader/docs/DATA_FORMAT.md <<'EOF'
# Candle CSV format

Export XAUUSD candles and save a CSV with exactly these required columns (additional columns are ignored):

`time,open,high,low,close,volume`

Example:

```csv
time,open,high,low,close,volume
2026-12-18T00:00:00Z,2650.10,2651.20,2649.80,2650.90,120
```

Use completed candles, not a changing live candle. Timestamps should include a timezone; UTC is recommended. The bot rejects malformed OHLC rows and stale data.
EOF
cat > /mnt/data/grokbot/grok-bot-trader/docs/ARCHITECTURE.md <<'EOF'
# Architecture

CSV candle feed → validation and indicators → six specialist agents in parallel → Chief of Staff consensus → risk gates → local paper broker → JSONL journal.

The seven roles are Chief of Staff plus trend, momentum, volatility, structure, candle, and mean-reversion agents. They are deterministic rule-based agents, not hosted LLMs. This keeps the starter project reproducible and avoids API keys. The supervisor is scheduled in a loop and fails closed to HOLD on errors.

The included broker is a simulator only. It deliberately contains no live execution path. For an XAUUSD workflow, export candles from the user's own MT5 demo environment; do not assume Alpaca supports the user's gold CFD symbol.
EOF
cat > /mnt/data/grokbot/grok-bot-trader/bots/chief-of-staff.md <<'EOF'
# Chief of Staff
Combine six specialist votes. Require configured consensus. If data is stale, the kill switch is active, risk limits fail, or votes conflict, return HOLD.
EOF
for role in trend momentum volatility structure candle mean-reversion; do printf '# %s agent\nAnalyze only the supplied candle history and configured indicators. Return BUY, SELL, or HOLD with concise evidence. Never bypass the Chief of Staff or risk checks.\n' "$role" > "/mnt/data/grokbot/grok-bot-trader/bots/$role.md"; done
cat > /mnt/data/grokbot/grok-bot-trader/routines/every-5-minutes.md <<'EOF'
# Routine: every 5 minutes
Load the latest completed XAUUSD M5 candles, validate freshness, run all six agents concurrently, combine votes, apply risk gates, paper-simulate at most one open position, and append the outcome to the journal. Errors must produce HOLD.
EOF
cat > /mnt/data/grokbot/grok-bot-trader/scripts/setup.sh <<'EOF'
#!/usr/bin/env bash
set -e
python -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
[ -f desk.yaml ] || cp desk.example.yaml desk.yaml
EOF
cat > /mnt/data/grokbot/grok-bot-trader/scripts/start.sh <<'EOF'
#!/usr/bin/env bash
set -e
. .venv/bin/activate
exec gbt run --config desk.yaml
EOF
cat > /mnt/data/grokbot/grok-bot-trader/scripts/stop.sh <<'EOF'
#!/usr/bin/env bash
. .venv/bin/activate
gbt stop --config desk.yaml
EOF
chmod +x /mnt/data/grokbot/grok-bot-trader/scripts/*.sh
cd /mnt/data/grokbot/grok-bot-trader && python -m compileall -q src && cd /mnt/data/grokbot && zip -qr grok-bot-trader-xauusd.zip grok-bot-trader
ls -lh /mnt/data/grokbot/grok-bot-trader-xauusd.zip
bash -lc cd /mnt/data/grokbot/grok-bot-trader && PYTHONPATH=src pytest -q