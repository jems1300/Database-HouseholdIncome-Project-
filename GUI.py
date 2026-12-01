import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
import pydeck as pdk
import streamlit as st

st.set_page_config(page_title="Database Project", layout="wide")

SQL_FILE = Path(__file__).parent / "house.sql"

# Approximate center point of each ZIP code in your database (San Antonio, TX).
# Add a row here whenever you add a new ZIP to neighborhood_benchmarks.
ZIP_COORDS = {
    "78207": (29.4200, -98.5300),
    "78201": (29.4700, -98.5300),
    "78242": (29.3600, -98.5900),
    "78240": (29.5200, -98.5700),
    "78250": (29.5000, -98.6700),
    "78215": (29.4400, -98.4800),
}

BRACKET_COLORS = {
    "Deep Poverty / Very Low": [215, 48, 39],
    "Low Income": [252, 141, 89],
    "Near Median (Threshold Tier)": [254, 224, 80],
    "Above Median": [69, 117, 180],
}


# ---------------------------------------------------------------- data loading
@st.cache_resource
def get_connection():
    """Builds an in-memory SQLite database from house.sql."""
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.executescript(SQL_FILE.read_text())
    return conn


@st.cache_data
def load_tables():
    conn = get_connection()

    households = pd.read_sql_query(
        """
        SELECT h.household_id, b.bracket_name, h.zip, h.annual_income,
               h.household_size, h.credit_score, n.area_average_income
        FROM households h
        JOIN income_brackets b ON b.bracket_id = h.bracket_id
        JOIN neighborhood_benchmarks n ON n.zip = h.zip
        """,
        conn,
    )
    programs = pd.read_sql_query("SELECT * FROM opportunity_resources", conn)
    barriers = pd.read_sql_query(
        """
        SELECT l.log_id, l.household_id, h.zip AS household_zip, h.annual_income,
               h.credit_score, o.resource_name, o.category, l.access_status
        FROM household_barrier_log l
        JOIN households h ON h.household_id = l.household_id
        JOIN opportunity_resources o ON o.opportunity_id = l.opportunity_id
        """,
        conn,
    )
    zips = pd.read_sql_query("SELECT * FROM neighborhood_benchmarks", conn)

    # Map coordinates. Households get a small fixed offset so they don't stack.
    for df in (households, programs, zips):
        df["lat"] = df["zip"].map(lambda z: ZIP_COORDS.get(z, (np.nan, np.nan))[0])
        df["lon"] = df["zip"].map(lambda z: ZIP_COORDS.get(z, (np.nan, np.nan))[1])

    rng = np.random.default_rng(42)
    households["lat"] += rng.uniform(-0.012, 0.012, len(households))
    households["lon"] += rng.uniform(-0.012, 0.012, len(households))

    households["color"] = households["bracket_name"].map(BRACKET_COLORS)
    return households, programs, barriers, zips


households, programs, barriers, zips = load_tables()

# --------------------------------------------------------------------- sidebar
st.sidebar.header("Map Filters")

layer_choice = st.sidebar.multiselect(
    "Layers to show",
    ["Households", "Programs", "ZIP average income"],
    default=["Households", "Programs"],
)

sel_zips = st.sidebar.multiselect(
    "ZIP codes", sorted(households["zip"].unique()), default=sorted(households["zip"].unique())
)
sel_brackets = st.sidebar.multiselect(
    "Income brackets", list(BRACKET_COLORS), default=list(BRACKET_COLORS)
)

inc_min, inc_max = int(households["annual_income"].min()), int(households["annual_income"].max())
income_range = st.sidebar.slider("Annual income ($)", inc_min, inc_max, (inc_min, inc_max), step=500)
credit_range = st.sidebar.slider("Credit score", 300, 850, (300, 850))
size_range = st.sidebar.slider(
    "Household size",
    int(households["household_size"].min()),
    int(households["household_size"].max()),
    (int(households["household_size"].min()), int(households["household_size"].max())),
)

st.sidebar.markdown("---")
st.sidebar.subheader("Program eligibility")
program_name = st.sidebar.selectbox("Check against program", ["(none)"] + programs["resource_name"].tolist())
status_filter = st.sidebar.radio(
    "Show households that are",
    ["All", "Meet criteria", "Blocked by income", "Blocked by credit"],
    disabled=(program_name == "(none)"),
)

categories = sorted(programs["category"].unique())
sel_categories = st.sidebar.multiselect("Program categories", categories, default=categories)

# ----------------------------------------------------------------- apply filters
filtered = households[
    households["zip"].isin(sel_zips)
    & households["bracket_name"].isin(sel_brackets)
    & households["annual_income"].between(*income_range)
    & households["credit_score"].between(*credit_range)
    & households["household_size"].between(*size_range)
].copy()

if program_name != "(none)":
    prog = programs[programs["resource_name"] == program_name].iloc[0]
    over_income = filtered["annual_income"] > prog["income_cutoff"]
    low_credit = filtered["credit_score"] < prog["min_credit_score"]
    filtered["program_status"] = np.select(
        [over_income, low_credit], ["Over income cutoff", "Below credit minimum"], "Meets criteria"
    )
    if status_filter == "Meet criteria":
        filtered = filtered[~over_income & ~low_credit]
    elif status_filter == "Blocked by income":
        filtered = filtered[over_income]
    elif status_filter == "Blocked by credit":
        filtered = filtered[low_credit & ~over_income]
else:
    filtered["program_status"] = "-"

shown_programs = programs[programs["category"].isin(sel_categories) & programs["zip"].isin(sel_zips)]
shown_zips = zips[zips["zip"].isin(sel_zips)]

# ------------------------------------------------------------------------ page
st.title("Database Project")

tab_map, tab_search, tab_barriers = st.tabs(["Map", "Search", "Barrier Log"])

# ---------------------------------------------------------------------- Map tab
with tab_map:
    c1, c2, c3 = st.columns(3)
    c1.metric("Households shown", len(filtered))
    c2.metric("Programs shown", len(shown_programs))
    c3.metric(
        "Avg income (shown)",
        f"${filtered['annual_income'].mean():,.0f}" if len(filtered) else "n/a",
    )

    layers = []

    if "ZIP average income" in layer_choice and len(shown_zips):
        z = shown_zips.copy()
        z["radius"] = z["area_average_income"] / 25  # bigger circle = higher average income
        layers.append(
            pdk.Layer(
                "ScatterplotLayer",
                data=z,
                get_position="[lon, lat]",
                get_radius="radius",
                get_fill_color=[120, 120, 120, 60],
                pickable=True,
            )
        )

    if "Households" in layer_choice and len(filtered):
        layers.append(
            pdk.Layer(
                "ScatterplotLayer",
                data=filtered,
                get_position="[lon, lat]",
                get_radius=180,
                get_fill_color="color",
                get_line_color=[0, 0, 0],
                line_width_min_pixels=1,
                stroked=True,
                pickable=True,
            )
        )

    if "Programs" in layer_choice and len(shown_programs):
        layers.append(
            pdk.Layer(
                "ScatterplotLayer",
                data=shown_programs,
                get_position="[lon, lat]",
                get_radius=320,
                get_fill_color=[0, 128, 0, 200],
                pickable=True,
            )
        )

    tooltip = {
        "html": (
            "<b>{resource_name}</b> {bracket_name}<br/>"
            "ZIP: {zip}<br/>"
            "Income: {annual_income}<br/>"
            "Credit: {credit_score}<br/>"
            "Household size: {household_size}<br/>"
            "Program status: {program_status}<br/>"
            "Avg area income: {area_average_income}<br/>"
            "Category: {category}<br/>"
            "Cutoff: {income_cutoff} / min credit: {min_credit_score}<br/>"
            "{barrier_description}"
        ),
        "style": {"color": "white", "fontSize": "12px"},
    }

    st.pydeck_chart(
        pdk.Deck(
            map_style=None,
            initial_view_state=pdk.ViewState(latitude=29.4241, longitude=-98.5500, zoom=10.2, pitch=0),
            layers=layers,
            tooltip=tooltip,
        ),
        use_container_width=True,
    )

    st.markdown(
        "**Legend:** "
        + " ".join(
            f"<span style='color:rgb({c[0]},{c[1]},{c[2]})'>&#9679;</span> {n}"
            for n, c in BRACKET_COLORS.items()
        )
        + " &nbsp; <span style='color:#1e1e1e'>&#9679;</span> Program (large dot)",
        unsafe_allow_html=True,
    )

    if st.checkbox("Show filtered data table"):
        st.dataframe(
            filtered.drop(columns=["lat", "lon", "color"]), use_container_width=True, hide_index=True
        )

# -------------------------------------------------------------------- Search tab
with tab_search:
    query = st.text_input("Search households, programs, and barrier log:", placeholder="e.g. 78207, housing, credit")
    scope = st.multiselect("Search in", ["Households", "Programs", "Barrier log"],
                           default=["Households", "Programs", "Barrier log"])

    def text_match(df, q):
        if not q:
            return df
        mask = df.astype(str).apply(lambda col: col.str.contains(q, case=False, regex=False)).any(axis=1)
        return df[mask]

    if query:
        if "Households" in scope:
            res = text_match(households.drop(columns=["lat", "lon", "color"]), query)
            st.subheader(f"Households ({len(res)})")
            st.dataframe(res, use_container_width=True, hide_index=True)
        if "Programs" in scope:
            res = text_match(programs.drop(columns=["lat", "lon"]), query)
            st.subheader(f"Programs ({len(res)})")
            st.dataframe(res, use_container_width=True, hide_index=True)
        if "Barrier log" in scope:
            res = text_match(barriers, query)
            st.subheader(f"Barrier log ({len(res)})")
            st.dataframe(res, use_container_width=True, hide_index=True)
    else:
        st.info("Type something above to search across the database.")

    with st.expander("Run a custom SQL query (read-only SELECT)"):
        sql = st.text_area("SQL", "SELECT * FROM households LIMIT 10;")
        if st.button("Run query"):
            if not sql.strip().lower().startswith("select"):
                st.error("Only SELECT statements are allowed.")
            else:
                try:
                    st.dataframe(pd.read_sql_query(sql, get_connection()), use_container_width=True)
                except Exception as e:
                    st.error(str(e))

# ------------------------------------------------------------- Barrier log tab
with tab_barriers:
    status = st.multiselect(
        "Access status",
        sorted(barriers["access_status"].unique()),
        default=sorted(barriers["access_status"].unique()),
    )
    st.dataframe(barriers[barriers["access_status"].isin(status)], use_container_width=True, hide_index=True)
    st.bar_chart(barriers.groupby(["resource_name", "access_status"]).size().unstack(fill_value=0))