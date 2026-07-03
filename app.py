import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

# ------------------------------------------------------------------
# 1. Page configuration
# ------------------------------------------------------------------
st.set_page_config(
    page_title="Elgeyo-Marakwet Services Dashboard",
    layout="wide",
)

st.title("Elgeyo-Marakwet County Health Services Dashboard")
st.write(
    "Monitor healthcare service utilization across the four sub-counties of "
    "Elgeyo-Marakwet. Use the filters to explore patient visits, service demand, "
    "and trends over time"
)

# ------------------------------------------------------------------
# 2. Data loading layer (cached for performance)
# ------------------------------------------------------------------
@st.cache_data
def load_data() -> pd.DataFrame:
    """Generate a reproducible synthetic healthcare utilization dataset (2024-2025)."""
    rng = np.random.default_rng(42)

    dates = pd.date_range("2024-01-01", "2025-12-31", freq="D")
    regions = ["Keiyo North", "Keiyo South", "Marakwet East", "Marakwet West"]
    categories = ["Outpatient", "Maternal Health", "Immunization", "Laboratory", "Pharmacy"]

    records = []
    for date in dates:
        for region in regions:
            for category in categories:
                # Base level per category, seasonal effect, weekly effect, noise
                base = {"Outpatient": 180, "Maternal Health": 60,
                        "Immunization": 90, "Laboratory": 120, "Pharmacy": 150}[category]
                #seasonal = 1 + 0.25 * np.sin(2 * np.pi * (date.dayofyear / 365))
                month = date.month

                if month in [3, 4, 5]:
                    seasonal = 1.20
                elif month in [10, 11]:
                    seasonal = 1.15
                else:
                    seasonal = 1.0
                weekend = 1.2 if date.dayofweek >= 5 else 1.0
                noise = rng.normal(1.0, 0.15)
               
                patients = max(int(base * seasonal * weekend * noise), 5)
                records.append(
                    {"date": date, "region": region, "category": category,
                     "patients": patients}
                )

    df = pd.DataFrame(records)
    df["month"] = df["date"].dt.to_period("M").dt.to_timestamp()
    return df


df = load_data()

# ------------------------------------------------------------------
# 3. Sidebar — user input controls
# ------------------------------------------------------------------
st.sidebar.header("Filter Options")

regions_selected = st.sidebar.multiselect(
    "Region:",
    options=sorted(df["region"].unique()),
    default=sorted(df["region"].unique()),
)

categories_selected = st.sidebar.multiselect(
    "Health Service:",
    options=sorted(df["category"].unique()),
    default=sorted(df["category"].unique()),
)

min_date = df["date"].min().date()
max_date = df["date"].max().date()
date_range = st.sidebar.date_input(
    "Date range:",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date,
)

metric_selected = "patients"

# Guard against a half-selected date range
if isinstance(date_range, tuple) and len(date_range) == 2:
    start_date, end_date = date_range
else:
    start_date, end_date = min_date, max_date

# ------------------------------------------------------------------
# 4. Reactive filtering
# ------------------------------------------------------------------
filtered = df[
    df["region"].isin(regions_selected)
    & df["category"].isin(categories_selected)
    & (df["date"].dt.date >= start_date)
    & (df["date"].dt.date <= end_date)
]

if filtered.empty:
    st.warning("No data matches the current filters. Adjust the sidebar selections.")
    st.stop()

# ------------------------------------------------------------------
# 5. KPI summary metrics (top of page)
# ------------------------------------------------------------------
total_patients = filtered["patients"].sum()
avg_daily = filtered.groupby("date")["patients"].sum().mean()
top_region = (
    filtered.groupby("region")["patients"]
    .sum()
    .idxmax()
)
top_service = (
    filtered.groupby("category")["patients"]
    .sum()
    .idxmax()
)

# Compare last 30 days in range vs the previous 30 days for a delta
recent_cutoff = pd.Timestamp(end_date) - pd.Timedelta(days=30)
prior_cutoff = recent_cutoff - pd.Timedelta(days=30)

recent = filtered[filtered["date"] > recent_cutoff]["patients"].sum()

prior = filtered[
    (filtered["date"] > prior_cutoff)
    & (filtered["date"] <= recent_cutoff)
]["patients"].sum()

delta_pct = ((recent - prior) / prior * 100) if prior else 0

col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Patients", f"{total_patients:,}")
col2.metric("Average Daily Visits", f"{avg_daily:.0f}")
col3.metric("Busiest Sub-County", top_region)
col4.metric("Last 30 Days", f"{recent:,}", f"{delta_pct:+.1f}%")

st.divider()

# ------------------------------------------------------------------
# 6. Charts — trend, comparison, distribution (tabbed layout)
# ------------------------------------------------------------------
metric_label = "Patient Visits"

tab_trend, tab_compare, tab_dist = st.tabs(
    ["Trend over time", "Sub-County comparison", "Distribution"]
)

with tab_trend:
    monthly = (
        filtered.groupby(["month", "category"], as_index=False)[metric_selected].sum()
    )
    fig_trend = px.line(
        monthly,
        x="month",
        y=metric_selected,
        color="category",
        markers=True,
        title=f"Monthly {metric_label} by Health Service",
        labels={
            "category": "Health Service",
            "patients": "Patient Visits"
        },
    )
    st.plotly_chart(fig_trend, use_container_width=True)

with tab_compare:
    left, right = st.columns(2)

    by_region = (
        filtered.groupby(["region", "category"], as_index=False)[metric_selected].sum()
    )
    fig_region = px.bar(
        by_region,
        x="region",
        y=metric_selected,
        color="category",
        barmode="group",
        title=f"{metric_label} by Sub-County and Health Service",
        labels={
            "category": "Health Service",
            "patients": "Patient Visits"
        },
    )
    left.plotly_chart(fig_region, use_container_width=True)

    share = filtered.groupby("category", as_index=False)[metric_selected].sum()
    fig_share = px.pie(
        share,
        names="category",
        values=metric_selected,
        title=f"Health Service Utilization",
        hole=0.45,
    )
    right.plotly_chart(fig_share, use_container_width=True)

with tab_dist:
    daily = (
        filtered.groupby(["date", "region"], as_index=False)[metric_selected].sum()
    )
    fig_dist = px.histogram(
        daily,
        x=metric_selected,
        color="region",
        barmode="overlay",
        opacity=0.65,
        nbins=40,
        title=f"Distribution of Daily {metric_label} by Sub-County",
        labels={
            "category": "Health Service",
            "patients": "Patient Visits"
        },
        
    )
    fig_dist.update_layout(
            hovermode="x unified"
        )
    st.plotly_chart(fig_dist, use_container_width=True)

# ------------------------------------------------------------------
# 7. Data preview
# ------------------------------------------------------------------
with st.expander("View filtered data"):
    st.write(f"{len(filtered):,} rows after filtering")
    st.dataframe(filtered.drop(columns="month"), use_container_width=True)
    st.download_button(
        "Download filtered data as CSV",
        data=filtered.drop(columns="month").to_csv(index=False).encode("utf-8"),
        file_name="health_services_data.csv",
        mime="text/csv",
    )

st.caption("Synthetic healthcare utilization data for demonstration purposes (2024–2025).")
