import streamlit as st

st.set_page_config(
    page_title="Grok Gold Trader",
    page_icon="🥇",
    layout="wide"
)

st.title("🥇 Grok Gold AI Trader")
st.subheader("XAUUSD Trading Dashboard")

st.metric("Trading Mode", "DEMO")

st.info("AI Gold Analysis Dashboard")

col1, col2, col3 = st.columns(3)

with col1:
    st.success("BUY")

with col2:
    st.error("SELL")

with col3:
    st.warning("HOLD")

st.header("Risk Management")

balance = st.number_input(
    "Demo Balance ($)", value=1000
)

risk = st.slider("Risk Percentage", 1, 5, 1)

st.write("Demo Balance:", balance)
st.write("Risk:", str(risk) + "%")

st.warning("Paper Trading Only. No real trades.")
