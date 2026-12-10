"""Local browser demo: upload, prepare, search."""

from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from clonehunter.gemini_client import (
    GeminiClient,
    GeminiError,
    MemoryStore,
    Paused,
    cache_key,
)
from clonehunter.project import prepare, read_zip, search

load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=False)
st.set_page_config(page_title="CloneHunter", page_icon="🔎")
st.title("CloneHunter")
st.write("Upload Java source and describe a function to find its implementation.")
st.caption("Try sample_codebase.zip from the project folder. Only Java is supported.")
upload = st.file_uploader("Codebase ZIP", type=["zip"], max_upload_size=2)

if upload is not None:
    data = upload.getvalue()
    identity = cache_key(data.hex())
    if st.session_state.get("upload_id") != identity:
        old = st.session_state.pop("client", None)
        if old:
            old.close()
        for key in ("methods", "records", "results"):
            st.session_state.pop(key, None)
        st.session_state.upload_id = identity
        try:
            methods, warnings = read_zip(data)
            st.session_state.methods = methods
            st.session_state.records = {}
            st.session_state.store = MemoryStore()
            st.session_state.warnings = warnings
        except ValueError as error:
            st.session_state.upload_error = str(error)
        else:
            st.session_state.pop("upload_error", None)
    if "upload_error" in st.session_state:
        st.error(st.session_state.upload_error)
    else:
        methods, records = st.session_state.methods, st.session_state.records
        status = st.empty()
        for warning in st.session_state.warnings:
            st.warning(warning)
        if st.button("Prepare codebase" if not records else "Resume / check preparation"):
            try:
                if "client" not in st.session_state:
                    st.session_state.client = GeminiClient(st.session_state.store)
                client = st.session_state.client
                client.calls = 0
                with st.spinner(
                    "Preparing methods. Free-tier requests are spaced out; please wait."
                ):
                    prepare(methods, records, client)
                st.success(f"Ready: {len(records)} methods. Enter a function description below.")
            except (GeminiError, ValueError) as error:
                st.warning(
                    f"{error} Prepared {len(records)}/{len(methods)} methods. Retry to resume."
                )
        status.write(f"{len(methods)} methods found · {len(records)} ready to search")
        ready = len(records) == len(methods)
        with st.form("search"):
            query = st.text_input(
                "What function do you need?", placeholder="Clamp a number between two bounds"
            )
            submitted = st.form_submit_button("Find function", disabled=not ready)
        if submitted:
            st.session_state.pop("results", None)
            try:
                client = st.session_state.client
                client.calls = 0
                with st.spinner("Finding and checking related functions..."):
                    st.session_state.results = search(records, query, client)
            except Paused as error:
                st.warning(str(error))
            except (GeminiError, ValueError) as error:
                st.error(str(error))
        if "results" in st.session_state:
            if not st.session_state.results:
                st.info(
                    "No likely match was found among the retrieved methods. Try a different description."
                )
            for result in st.session_state.results:
                st.subheader(result["signature"])
                st.caption(
                    f"{result['relative_path']} · lines {result['start_line']}–{result['end_line']} · similarity {result['score']:.3f}"
                )
                st.write(result["assessment"]["reason"])
                st.code(result["source"], language="java")
        st.caption(
            "Matches are suggestions, not proof of equivalence. Uploads and cached work stay in this session."
        )
