import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
import numpy as np

st.set_page_config(
    page_title="GROCK AI TRADER",
    page_icon="🥇",
    layout="wide"
)

st.title("🥇 GROCK AI TRADER")
st.caption("XAUUSD ANALYSIS • M5")

@st.cache_data(ttl=300)
def get_data():
    df = yf.download(
        "GC=F",
        period="5d",
        interval="5m",
        progress=False
    )

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    return df.dropna()

if st.button("🔄 Refresh Market"):
    st.cache_data.clear()

try:
    df = get_data()

    if df.empty or len(df) < 50:
        st.error("Not enough market data.")
        st.stop()

    close = df["Close"]
    high = df["High"]
    low = df["Low"]

    # EMA
    df["EMA20"] = close.ewm(span=20).mean()
    df["EMA50"] = close.ewm(span=50).mean()

    # RSI
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(alpha=1/14).mean()
    avg_loss = loss.ewm(alpha=1/14).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    df["RSI"] = 100 - (100 / (1 + rs))

    # MACD
    ema12 = close.ewm(span=12).mean()
    ema26 = close.ewm(span=26).mean()

    df["MACD"] = ema12 - ema26
    df["Signal"] = df["MACD"].ewm(span=9).mean()

    # ATR
    previous = close.shift(1)

    tr = pd.concat([
        high - low,
        (high - previous).abs(),
        (low - previous).abs()
    ], axis=1).max(axis=1)

    df["ATR"] = tr.rolling(14).mean()

    last = df.iloc[-1]

    price = float(last["Close"])
    rsi = float(last["RSI"])
    ema20 = float(last["EMA20"])
    ema50 = float(last["EMA50"])
    macd = float(last["MACD"])
    signal_line = float(last["Signal"])
    atr = float(last["ATR"])

    buy_points = 0
    sell_points = 0

    if price > ema20 > ema50:
        buy_points += 1

    if price < ema20 < ema50:
        sell_points += 1

    if macd > signal_line:
        buy_points += 1
    elif macd < signal_line:
        sell_points += 1

    if 50 < rsi < 70:
        buy_points += 1
    elif 30 < rsi < 50:
        sell_points += 1

    st.divider()

    a, b, c = st.columns(3)

    a.metric("GOLD FUTURES PRICE", f"${price:,.2f}")
    b.metric("RSI", f"{rsi:.2f}")
    c.metric("EMA 20", f"{ema20:.2f}")

    st.subheader("🤖 GROCK M5 SIGNAL")

    entry = price

    if buy_points >= 3:
        st.success("🟢 BUY SIGNAL")

        sl = entry - (1.5 * atr)
        tp = entry + (3 * atr)

        st.write("Entry:", round(entry, 2))
        st.write("Stop Loss:", round(sl, 2))
        st.write("Take Profit:", round(tp, 2))

    elif sell_points >= 3:
        st.error("🔴 SELL SIGNAL")

        sl = entry + (1.5 * atr)
        tp = entry - (3 * atr)

        st.write("Entry:", round(entry, 2))
        st.write("Stop Loss:", round(sl, 2))
        st.write("Take Profit:", round(tp, 2))

    else:
        st.warning("🟡 WAIT — No clear signal")

    st.write("BUY score:", buy_points, "/ 3")
    st.write("SELL score:", sell_points, "/ 3")

    st.divider()

    st.subheader("📊 GOLD M5 CHART")

    fig = go.Figure()

    fig.add_trace(go.Candlestick(
        x=df.index,
        open=df["Open"],
        high=df["High"],
        low=df["Low"],
        close=df["Close"],
        name="Gold"
    ))

    fig.add_trace(go.Scatter(
        x=df.index,
        y=df["EMA20"],
        name="EMA 20"
    ))

    fig.add_trace(go.Scatter(
        x=df.index,
        y=df["EMA50"],
        name="EMA 50"
    ))

    fig.update_layout(
        template="plotly_dark",
        height=550,
        xaxis_rangeslider_visible=False
    )

    st.plotly_chart(fig, use_container_width=True)

    st.info(
        "Data source: Yahoo Finance Gold Futures (GC=F). "
        "This is not the exact JustMarkets XAUUSD feed."
    )

    st.warning(
        "DEMO ONLY. Signals are technical rules, not guaranteed predictions. "
        "No real trades are executed."
    )

except Exception as e:
    st.error("Market data error")
    st.write(str(e))