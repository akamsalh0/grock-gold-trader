import streamlit as st
import requests
import streamlit.components.v1 as components

st.set_page_config(
    page_title="Grock Gold Trader",
    page_icon="🥇",
    layout="wide"
)

st.title("🥇 XAUUSD Gold Trader")

@st.cache_data(ttl=30)
def get_gold_price():
    url = "https://api.gold-api.com/price/XAU"
    r = requests.get(url, timeout=10)
    r.raise_for_status()
    return r.json()

try:
    data = get_gold_price()
    st.metric("Gold Spot Price", f"${data['price']:,.2f}")
except Exception:
    st.error("Gold price is temporarily unavailable.")

st.subheader("📊 Live Gold Chart")

timeframe = st.selectbox(
    "Select Timeframe",
    ["1 minute", "5 minutes", "15 minutes", "30 minutes", "1 hour", "4 hours", "1 day"],
    index=1
)

intervals = {
    "1 minute": "1",
    "5 minutes": "5",
    "15 minutes": "15",
    "30 minutes": "30",
    "1 hour": "60",
    "4 hours": "240",
    "1 day": "D"
}

interval = intervals[timeframe]

chart = f"""
<div class="tradingview-widget-container" style="height:600px;width:100%">
  <div id="tradingview_chart" style="height:600px;width:100%"></div>
  <script type="text/javascript" src="https://s3.tradingview.com/tv.js"></script>
  <script type="text/javascript">
  new TradingView.widget({{
    "autosize": true,
    "symbol": "OANDA:XAUUSD",
    "interval": "{interval}",
    "timezone": "Asia/Baghdad",
    "theme": "dark",
    "style": "1",
    "locale": "en",
    "enable_publishing": false,
    "allow_symbol_change": true,
    "container_id": "tradingview_chart"
  }});
  </script>
</div>
"""

components.html(chart, height=620)

st.info("Chart provided by TradingView. Price may differ from JustMarkets.")

st.warning("DEMO ONLY — No real trades.")
