import pandas as pd
import streamlit as st
import folium
from streamlit_folium import st_folium

from lib.auth import require_auth, render_account_sidebar
from lib.db import get_connection
from lib.html_safety import is_http_url, report_popup_html

st.set_page_config(page_title="City Guide Admin", layout="wide")

if not require_auth():
    st.stop()

conn = get_connection()


# --- Data Fetching ---
@st.cache_data(ttl=60)
def fetch_reports():
    query = """
    SELECT
        id,
        category,
        description,
        status,
        photo_url,
        created_at,
        resolved_at,
        ST_Y(location::geometry) as lat,
        ST_X(location::geometry) as lng
    FROM problem_reports
    ORDER BY created_at DESC
    """
    return pd.read_sql(query, conn)


# --- Status Update Action with confirmation ---
def advance_status(report_id, current_status):
    new_status = 'in_progress' if current_status == 'reported' else 'fixed'
    try:
        cur = conn.cursor()
        if new_status == 'fixed':
            cur.execute(
                "UPDATE problem_reports SET status = %s, resolved_at = NOW() WHERE id = %s AND status = %s",
                (new_status, report_id, current_status)
            )
        else:
            cur.execute(
                "UPDATE problem_reports SET status = %s WHERE id = %s AND status = %s",
                (new_status, report_id, current_status)
            )
        conn.commit()
        cur.close()
        fetch_reports.clear()
        st.rerun()
    except Exception as e:
        # The connection is cached for the whole server process; without a
        # rollback it stays in an aborted transaction and every later query
        # fails until Streamlit restarts.
        conn.rollback()
        st.error(f"Failed to update status: {e}")


# --- Header ---
st.title("🏛️ Admin Dashboard — Civic Reports")
render_account_sidebar()

# Load data
df = fetch_reports()

if df.empty:
    st.info("No reports found in the database.")
    st.stop()


# --- Summary Metrics ---
st.subheader("📊 Overview")
col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Reports", len(df))
col2.metric("🔴 Reported", len(df[df['status'] == 'reported']))
col3.metric("🟠 In Progress", len(df[df['status'] == 'in_progress']))
col4.metric("🟢 Fixed", len(df[df['status'] == 'fixed']))

# Category breakdown
st.sidebar.header("📈 By Category")
for cat, count in df['category'].value_counts().items():
    st.sidebar.write(f"**{cat}**: {count}")

st.sidebar.markdown("---")


# --- Sidebar Filters ---
st.sidebar.header("🔍 Filters")
status_filter = st.sidebar.multiselect("Status", options=df['status'].unique(), default=df['status'].unique())
category_filter = st.sidebar.multiselect("Category", options=df['category'].unique(), default=df['category'].unique())

filtered_df = df[(df['status'].isin(status_filter)) & (df['category'].isin(category_filter))]


# --- Interactive Map View ---
st.subheader("🗺️ Geographic Overview")
mappable_df = filtered_df.dropna(subset=['lat', 'lng'])
if not mappable_df.empty:
    center_lat = mappable_df['lat'].mean()
    center_lng = mappable_df['lng'].mean()
    m = folium.Map(location=[center_lat, center_lng], zoom_start=13)

    colors = {'reported': 'red', 'in_progress': 'orange', 'fixed': 'green'}

    for idx, row in mappable_df.iterrows():
        color = colors.get(row['status'], 'blue')
        # Citizen-written fields rendered as HTML — see lib/html_safety.py.
        popup_html = report_popup_html(
            row['category'],
            row['status'],
            row['description'] if pd.notna(row['description']) else None,
            row['photo_url'] if pd.notna(row['photo_url']) else None,
        )

        folium.Marker(
            [row['lat'], row['lng']],
            popup=popup_html,
            icon=folium.Icon(color=color, icon='info-sign')
        ).add_to(m)

    st_folium(m, width=1000, height=500)
else:
    st.warning("No data matches the selected filters.")


# --- Data Table and Actions ---
st.subheader("📋 Actionable Reports")

for idx, row in filtered_df.iterrows():
    created_label = row['created_at'].strftime('%Y-%m-%d') if pd.notna(row.get('created_at')) else 'Unknown date'
    with st.expander(f"{row['category']} — {row['status'].replace('_', ' ').title()} ({created_label})"):
        cols = st.columns([2, 1, 1])

        with cols[0]:
            st.write(f"**Description:** {row['description'] if pd.notna(row['description']) else 'N/A'}")
            coords_text = f"{row['lat']:.5f}, {row['lng']:.5f}" if pd.notna(row.get('lat')) and pd.notna(row.get('lng')) else "N/A"
            st.write(f"**Coordinates:** {coords_text}")
            if pd.notna(row.get('resolved_at')):
                st.write(f"**Resolved at:** {row['resolved_at'].strftime('%Y-%m-%d %H:%M')}")
            photo = str(row['photo_url'])
            if photo.startswith("report-private/"):
                try:
                    data = st.session_state["client"].storage.from_("report-private").download(photo.split("/",1)[1])
                    st.image(data, width=300)
                except Exception:
                    st.warning("Private photo unavailable. Check your session.")
            elif is_http_url(row['photo_url']):
                st.image(row['photo_url'], width=300)

        with cols[1]:
            st.write(f"**Current Status:** {row['status']}")

        with cols[2]:
            if row['status'] == 'reported':
                # Confirmation via checkbox before status change
                confirm_key = f"confirm_{row['id']}"
                st.checkbox("I confirm this action", key=confirm_key)
                if st.button("▶ Mark In Progress", key=f"btn_{row['id']}"):
                    if st.session_state.get(confirm_key):
                        advance_status(row['id'], row['status'])
                    else:
                        st.warning("Check the confirmation box first.")
            elif row['status'] == 'in_progress':
                confirm_key = f"confirm_{row['id']}"
                st.checkbox("I confirm this action", key=confirm_key)
                if st.button("✅ Mark as Fixed", key=f"btn_{row['id']}"):
                    if st.session_state.get(confirm_key):
                        advance_status(row['id'], row['status'])
                    else:
                        st.warning("Check the confirmation box first.")
            else:
                st.success("✅ Issue Resolved")
