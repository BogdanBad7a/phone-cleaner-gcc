import streamlit as st
import pandas as pd
from io import BytesIO
from phone_extractor import extract_gcc_phone_numbers, GCC_COUNTRIES

st.set_page_config(
    page_title="GCC Phone Cleaner",
    page_icon="📞",
    layout="centered",
)

st.title("GCC Phone Number Cleaner")
st.markdown(
    "Upload an Excel file and extract clean, deduplicated phone numbers "
    "from any GCC country."
)

# ── Country selector ──────────────────────────────────────────────────────────
country_options = ["All GCC"] + list(GCC_COUNTRIES.keys())
selected_label = st.selectbox(
    "Select country to extract",
    options=country_options,
    index=0,
    help="Choose a specific country or 'All GCC' to extract numbers from all six countries.",
)

selected_countries = None if selected_label == "All GCC" else [selected_label]

# ── File uploader ─────────────────────────────────────────────────────────────
uploaded_file = st.file_uploader(
    "Upload your Excel file",
    type=["xls", "xlsx"],
    help="All sheets will be scanned automatically.",
)

if uploaded_file:
    with st.spinner("Processing... please wait."):
        df = extract_gcc_phone_numbers(uploaded_file, selected_countries)

    if df.empty:
        st.warning("No valid GCC phone numbers found in the file.")
    else:
        total = len(df)
        st.success(f"Found **{total}** unique phone number{'s' if total != 1 else ''}.")

        # ── Summary by country ────────────────────────────────────────────────
        if selected_label == "All GCC":
            counts = df["Country"].value_counts().reset_index()
            counts.columns = ["Country", "Count"]
            st.dataframe(counts, use_container_width=True, hide_index=True)

        # ── Full results table ────────────────────────────────────────────────
        st.dataframe(df, use_container_width=True, hide_index=True)

        # ── Download buttons ──────────────────────────────────────────────────
        col1, col2 = st.columns(2)

        with col1:
            csv_data = df.to_csv(index=False).encode("utf-8")
            st.download_button(
                label="Download CSV",
                data=csv_data,
                file_name="gcc_phone_numbers.csv",
                mime="text/csv",
            )

        with col2:
            buffer = BytesIO()
            with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
                df.to_excel(writer, index=False, sheet_name="Phone Numbers")
            buffer.seek(0)
            st.download_button(
                label="Download Excel",
                data=buffer,
                file_name="gcc_phone_numbers.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )

# ── Info sidebar ──────────────────────────────────────────────────────────────
with st.sidebar:
    st.header("Supported Countries")
    country_info = {
        "UAE": "+971 — mobile 5X, landline 2/3/4/6/7",
        "Saudi Arabia": "+966 — mobile 5X, landline 1X",
        "Qatar": "+974 — 8-digit flat numbering",
        "Bahrain": "+973 — 8-digit flat numbering",
        "Kuwait": "+965 — 8-digit flat numbering",
        "Oman": "+968 — 8-digit flat numbering",
    }
    for country, desc in country_info.items():
        st.markdown(f"**{country}**  \n{desc}")

    st.markdown("---")
    st.markdown(
        "**Tips**\n"
        "- Works with messy, mixed-format data\n"
        "- Handles scientific notation, ranges, separators\n"
        "- Deduplicates across all sheets\n"
        "- Select a specific country to resolve ambiguous local numbers"
    )
