import streamlit as st
import requests
from datetime import datetime

st.set_page_config(page_title="Gold Trader", page_icon="🥇")

st.title("🥇 XAUUSD Gold Trader")

st.caption("Real Gold Spot Price")

@st.cache_data(ttl=30)
def get_gold_price():
    url = "https://api.gold-api.com/price/XAU"
    response = requests.get(url, timeout=10)
    response.raise_for_status()
    return response.json()

try:
    data = get_gold_price()
    price = data["price"]

    st.metric("Gold Price (USD)", f"${price:,.2f}")

    st.success("Price loaded successfully")

except Exception as e:
    st.error("Could not load Gold price")
    st.write(str(e))

st.warning("Spot price may differ from your JustMarkets XAUUSD quote.")
st.info("Demo only — no real trades.")
