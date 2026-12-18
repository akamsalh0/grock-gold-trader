import streamlit as st
import streamlit_autorefresh
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
import numpy as np

st.set_page_config(
    page_title="GROCK AI TRADER",
    page_icon="🥇",
    layout="wide"
)

st_autorefresh = streamlit_autorefresh.st_autorefresh
st_autorefresh(interval=60000, key="market_refresh")

st.title("🥇 GROCK AI TRADER")
st.caption("GOLD MARKET ANALYSIS • M5")

@st.cache_data(ttl=60)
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

try:
    df = get_data()

    if df.empty or len(df) < 50:
        st.error("Market data unavailable. Try again later.")
        st.stop()

    close = df["Close"]
    high = df["High"]
    low = df["Low"]

    df["EMA20"] = close.ewm(span=20).mean()
    df["EMA50"] = close.ewm(span=50).mean()

    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(alpha=1/14).mean()
    avg_loss = loss.ewm(alpha=1/14).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    df["RSI"] = 100 - (100 / (1 + rs))

    ema12 = close.ewm(span=12).mean()
    ema26 = close.ewm(span=26).mean()

    df["MACD"] = ema12 - ema26
    df["Signal"] = df["MACD"].ewm(span=9).mean()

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
    signal = float(last["Signal"])
    atr = float(last["ATR"])

    buy = 0
    sell = 0

    if price > ema20 > ema50:
        buy += 1
    elif price < ema20 < ema50:
        sell += 1

    if macd > signal:
        buy += 1
    elif macd < signal:
        sell += 1

    if 50 < rsi < 70:
        buy += 1
    elif 30 < rsi < 50:
        sell += 1

    st.divider()

    a, b, c = st.columns(3)
    a.metric("GOLD FUTURES", f"${price:,.2f}")
    b.metric("RSI", f"{rsi:.2f}")
    c.metric("EMA 20", f"{ema20:.2f}")

    st.subheader("🤖 GROCK M5 SIGNAL")

    if buy >= 3:
        st.success("🟢 BUY")
        st.write("Entry:", round(price, 2))
        st.write("Stop Loss:", round(price - 1.5 * atr, 2))
        st.write("Take Profit:", round(price + 3 * atr, 2))

    elif sell >= 3:
        st.error("🔴 SELL")
        st.write("Entry:", round(price, 2))
        st.write("Stop Loss:", round(price + 1.5 * atr, 2))
        st.write("Take Profit:", round(price - 3 * atr, 2))

    else:
        st.warning("🟡 WAIT — No clear signal")

    st.write("BUY score:", buy, "/ 3")
    st.write("SELL score:", sell, "/ 3")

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
        x=df.index, y=df["EMA20"], name="EMA 20"
    ))

    fig.add_trace(go.Scatter(
        x=df.index, y=df["EMA50"], name="EMA 50"
    ))

    fig.update_layout(
        template="plotly_dark",
        height=550,
        xaxis_rangeslider_visible=False
    )

    st.plotly_chart(fig, use_container_width=True)

    st.info(
        "Source: Yahoo Finance GC=F Gold Futures. "
        "This is not the exact JustMarkets XAUUSD price."
    )

    st.warning(
        "DEMO ONLY. Signals are not guaranteed. "
        "This app does not execute trades."
    )

except Exception as e:
    st.error("Market data error")
    st.write(str(e))