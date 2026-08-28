import json
import streamlit as st

from src.brief_generator import (
    generate_brief,
    render_markdown,
    _brief_to_dict,
)
from src.data_loader import AccountNotFoundError
from src.llm_client import LLMError


# -------------------------------------------------
# Page Configuration
# -------------------------------------------------

st.set_page_config(
    page_title="TAM account health summariser",
    page_icon=None,
    layout="wide",
    initial_sidebar_state="collapsed",
)


# -------------------------------------------------
# Custom Styling
# -------------------------------------------------

st.markdown(
    """
    <style>
        .block-container {
            max-width: 1100px;
            padding-top: 3rem;
            padding-bottom: 3rem;
        }

        h1 {
            font-size: 2rem !important;
            font-weight: 600 !important;
            margin-bottom: 0.3rem;
        }

        .stTextInput input {
            border-radius: 6px;
        }

        .stButton button {
            width: 100%;
            border-radius: 6px;
            font-weight: 500;
        }

        .brief-container {
            padding: 1.5rem;
            border: 1px solid #e6e6e6;
            border-radius: 8px;
            margin-top: 1rem;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


# -------------------------------------------------
# Header
# -------------------------------------------------

st.title("TAM account health summariser")


# -------------------------------------------------
# Input Section
# -------------------------------------------------

col1, col2 = st.columns([4, 1])

with col1:
    account_id = st.text_input(
        "Account Number",
        placeholder="Enter account number (e.g. ACC-3XXX)",
    )

with col2:
    st.write("")
    st.write("")
    generate_button = st.button(
        "Generate Brief",
        type="primary",
    )


# -------------------------------------------------
# Generate Brief
# -------------------------------------------------

if generate_button:

    if not account_id.strip():
        st.error("Please enter an account number.")

    else:
        try:
            with st.spinner("Generating account health brief..."):

                brief = generate_brief(
                    account_id.strip(),
                    use_cache=True,
                )

                brief_dict = _brief_to_dict(brief)
                markdown_output = render_markdown(brief)

            # Store results in session state
            st.session_state["brief"] = brief
            st.session_state["brief_dict"] = brief_dict
            st.session_state["markdown"] = markdown_output
            st.session_state["account_id"] = account_id.strip()

        except AccountNotFoundError as exc:
            st.error(f"Account not found: {exc}")

        except LLMError as exc:
            st.error(f"Unable to generate the brief: {exc}")

        except Exception as exc:
            st.error(f"An unexpected error occurred: {exc}")


# -------------------------------------------------
# Display Results
# -------------------------------------------------

if "brief" in st.session_state:

    st.divider()

    st.subheader(
        f"Account Brief: {st.session_state['account_id']}"
    )

    tab1, tab2 = st.tabs(
        ["Brief", "JSON"]
    )

    with tab1:

        st.markdown(
            st.session_state["markdown"]
        )

        st.download_button(
            label="Download Markdown",
            data=st.session_state["markdown"],
            file_name=(
                f"{st.session_state['account_id']}_brief.md"
            ),
            mime="text/markdown",
        )

    with tab2:

        json_output = json.dumps(
            st.session_state["brief_dict"],
            indent=2,
            sort_keys=True,
        )

        st.json(
            st.session_state["brief_dict"]
        )

        st.download_button(
            label="Download JSON",
            data=json_output,
            file_name=(
                f"{st.session_state['account_id']}_brief.json"
            ),
            mime="application/json",
        )