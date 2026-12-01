
import streamlit as st
import requests
import pandas as pd
from datetime import datetime, timezone

st.set_page_config(
    page_title="India Economic Dashboard",
    layout="wide"
)

SERIES = {
    "NY.GDP.MKTP.KD.ZG": ("Real GDP growth", "Annual %", "Annual change in real GDP"),
    "FP.CPI.TOTL.ZG": ("Consumer inflation", "Annual %", "Annual change in CPI"),
    "SL.UEM.TOTL.ZS": ("Unemployment", "% of labor force", "Modeled ILO estimate"),
    "PA.NUS.FCRF": ("Exchange rate", "INR per USD", "Annual average; higher means weaker INR"),
    "FI.RES.TOTL.CD": ("Foreign exchange reserves", "USD billions", "Includes gold; divided by 1 billion"),
    "BN.CAB.XOKA.GD.ZS": ("Current account balance", "% of GDP", "Current account relative to GDP")
}

@st.cache_data(ttl=3600)
def fetch():
    results = {}
    for code in SERIES:
        url = f"https://api.worldbank.org/v2/country/IND/indicator/{code}"
        r = requests.get(
            url,
            params={"format": "json", "date": "2000:2026", "per_page": 100},
            timeout=30
        )
        r.raise_for_status()
        raw = r.json()[1]
        df = pd.DataFrame(
            [(int(x["date"]), float(x["value"]))
             for x in raw if x["value"] is not None],
            columns=["Year", "Raw value"]
        ).sort_values("Year")
        if df.empty:
            raise ValueError(f"No observations for {code}")
        df["Value"] = df["Raw value"] / (
            1e9 if code == "FI.RES.TOTL.CD" else 1
        )
        results[code] = df
    return results, datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

st.title("India | Economic Dashboard")
st.write("How is India performing across growth, prices, labor markets and external stability?")
st.caption("World Bank World Development Indicators | 2000 onward")

@st.fragment(run_every="1h")
def dashboard():
    if st.button("Refresh now"):
        fetch.clear()

    try:
        data, stamp = fetch()
        st.session_state["last_good"] = (data, stamp)
    except Exception as e:
        st.error(f"Refresh failed: {e}")
        if "last_good" not in st.session_state:
            return
        data, stamp = st.session_state["last_good"]

    st.write(f"Last successful refresh: **{stamp}**")
    st.caption("Automatically refreshes hourly while the dashboard is open.")

    cols = st.columns(2)
    checks = []

    for i, (code, (name, unit, note)) in enumerate(SERIES.items()):
        df = data[code]
        last = df.iloc[-1]

        with cols[i % 2]:
            st.subheader(name)
            st.metric(unit, f"{last['Value']:,.2f}")
            st.line_chart(
                df.set_index("Year")["Value"],
                x_label="Year",
                y_label=unit
            )
            st.caption(
                f"Latest observation: {int(last['Year'])} | Annual | {note}"
            )
            st.markdown(
                f"[World Bank source](https://data.worldbank.org/indicator/{code}?locations=IN)"
            )

        checks.append({
            "Indicator": name,
            "Year": int(last["Year"]),
            "Raw source value": last["Raw value"],
            "Chart value": last["Value"],
            "Source API": f"https://api.worldbank.org/v2/country/IND/indicator/{code}?date={int(last['Year'])}&format=json"
        })

    st.subheader("Verification worksheet")
    st.caption("Compare each raw value against its original source using the links below.")

    st.dataframe(
        pd.DataFrame(checks),
        hide_index=True,
        column_config={
            "Source API": st.column_config.LinkColumn("Source API")
        }
    )

    st.download_button(
        "Download verification worksheet",
        pd.DataFrame(checks).to_csv(index=False),
        "verification.csv",
        "text/csv"
    )

dashboard()
