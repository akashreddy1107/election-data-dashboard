import streamlit as st
import sqlite3
import pandas as pd
import os
import plotly.express as px

# ------------------------------------
# Paths
# ------------------------------------
DB_PATH = os.path.join("db", "elections.db")

# ------------------------------------
# Streamlit Page Setup
# ------------------------------------
st.set_page_config(page_title="Election Data Dashboard", layout="wide")
st.title("🗳️ Local Election Data Explorer")

# ------------------------------------
# Load Data
# ------------------------------------
@st.cache_data
def load_data():
    con = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query("SELECT * FROM results", con)
    con.close()
    return df

df = load_data()
st.success(f"✅ Loaded {len(df):,} records from database")

# ------------------------------------
# Sidebar Filters
# ------------------------------------
st.sidebar.header("🔎 Filter Options")

# Filter by level
level = st.sidebar.multiselect("Select Level", sorted(df["level"].dropna().unique()))

# Filter by year
year = st.sidebar.multiselect("Select Year", sorted(df["year"].dropna().unique()))

# Candidate search
search_name = st.sidebar.text_input("Search Candidate Name")

# ------------------------------------
# Apply Filters
# ------------------------------------
filtered_df = df.copy()

if level:
    filtered_df = filtered_df[filtered_df["level"].isin(level)]

if year:
    filtered_df = filtered_df[filtered_df["year"].isin(year)]

if search_name:
    filtered_df = filtered_df[
        filtered_df["candidate"].str.contains(search_name, case=False, na=False)
    ]

# ------------------------------------
# Display Data
# ------------------------------------
st.write(f"### Showing {len(filtered_df):,} records")

st.dataframe(
    filtered_df[
        ["level", "year", "candidate", "party", "votes", "position", "is_winner"]
    ],
    use_container_width=True,
    height=500,
)

# ------------------------------------
# Summary Statistics
# ------------------------------------
st.subheader("📊 Summary Statistics")
col1, col2, col3 = st.columns(3)
col1.metric("Total Candidates", f"{filtered_df['candidate'].nunique():,}")
col2.metric("Total Parties", f"{filtered_df['party'].nunique():,}")
col3.metric("Total Votes Counted", f"{filtered_df['votes'].sum():,}")

# ------------------------------------
# Export Option
# ------------------------------------
st.download_button(
    label="💾 Download Filtered Data (CSV)",
    data=filtered_df.to_csv(index=False).encode("utf-8"),
    file_name="filtered_results.csv",
    mime="text/csv",
)

# ------------------------------------
# 📈 Visual Insights
# ------------------------------------
st.subheader("📈 Visual Insights")

# Top 10 parties by total votes
if not filtered_df.empty:
    party_votes = (
        filtered_df.groupby("party", dropna=True)["votes"]
        .sum()
        .sort_values(ascending=False)
        .head(10)
        .reset_index()
    )
    fig_party = px.bar(
        party_votes,
        x="party",
        y="votes",
        title="Top 10 Parties by Total Votes",
        text_auto=True,
    )
    st.plotly_chart(fig_party, use_container_width=True)

    # Votes by year (trend)
    if "year" in filtered_df.columns:
        yearly_votes = (
            filtered_df.groupby("year", dropna=True)["votes"]
            .sum()
            .reset_index()
            .sort_values("year")
        )
        fig_year = px.line(
            yearly_votes,
            x="year",
            y="votes",
            markers=True,
            title="Votes by Year (Trend)",
        )
        st.plotly_chart(fig_year, use_container_width=True)
else:
    st.warning("⚠️ No data available for the selected filters.")

