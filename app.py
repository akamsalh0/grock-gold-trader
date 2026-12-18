import streamlit as st
import requests
import streamlit.components.v1 as components

st.set_page_config(
    page_title="GROCK AI TRADER",
    page_icon="🥇",
    layout="wide"
)

st.markdown("""
<style>
.stApp {
    background: #080d18;
    color: white;
}
.block-container {
    padding-top: 2rem;
}
h1, h2, h3 {
    color: #f0b90b !important;
}
[data-testid="stMetric"] {
    background: #141d2e;
    padding: 20px;
    border-radius: 12px;
    border: 1px solid #27364d;
}
.stSelectbox, .stNumberInput {
    background: #141d2e;
}
</style>
""", unsafe_allow_html=True)

st.title("🥇 GROCK AI TRADER")
st.caption("XAUUSD • GOLD TRADING TERMINAL")

@st.cache_data(ttl=30)
def get_gold_price():
    response = requests.get(
        "https://api.gold-api.com/price/XAU",
        timeout=10
    )
    response.raise_for_status()
    return response.json()["price"]

try:
    price = get_gold_price()
    st.metric("GOLD SPOT PRICE", f"${price:,.2f}")
except Exception:
    st.warning("Gold price temporarily unavailable.")

st.divider()

col1, col2, col3 = st.columns(3)

with col1:
    st.metric("TRADING MODE", "DEMO")

with col2:
    st.metric("MARKET", "XAUUSD")

with col3:
    st.metric("STATUS", "ONLINE")

st.divider()

st.subheader("📊 GOLD LIVE CHART")

timeframe = st.selectbox(
    "TIMEFRAME",
    ["1", "5", "15", "30", "60", "240", "D"],
    index=1
)

chart = f"""
<div class="tradingview-widget-container"
style="height:600px;width:100%">
<div id="tv_chart" style="height:600px;width:100%"></div>
<script src="https://s3.tradingview.com/tv.js"></script>
<script>
new TradingView.widget({{
"autosize": true,
"symbol": "OANDA:XAUUSD",
"interval": "{timeframe}",
"timezone": "Asia/Baghdad",
"theme": "dark",
"style": "1",
"locale": "en",
"enable_publishing": false,
"allow_symbol_change": true,
"container_id": "tv_chart"
}});
</script>
</div>
"""

components.html(chart, height=620)

st.divider()

st.subheader("🤖 AI TRADING SIGNAL")

c1, c2, c3 = st.columns(3)

with c1:
    st.success("BUY")

with c2:
    st.error("SELL")

with c3:
    st.warning("HOLD")

st.caption(
    "Signal buttons are placeholders. "
    "Live AI analysis is not connected yet."
)

st.divider()

st.subheader("🛡️ RISK MANAGEMENT")

balance = st.number_input(
    "Demo Balance ($)",
    min_value=10,
    value=1000
)

risk = st.slider(
    "Risk per Trade (%)",
    1, 5, 1
)

st.metric(
    "Maximum Risk",
    f"${balance * risk / 100:.2f}"
)

st.warning(
    "DEMO ONLY — Automated trading is not enabled."
)

st.caption("GROCK AI TRADER • Built for XAUUSD")