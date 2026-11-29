import streamlit as st
import os
import tempfile
import pymupdf
from docx import Document
from metadata.scrubber import scrub_metadata
from utils.locales import t


def get_metadata_dict(filepath):
    ext = os.path.splitext(filepath)[1].lower()
    meta = {}

    if ext == ".pdf":
        doc = pymupdf.open(filepath)
        meta = doc.metadata
        doc.close()
    elif ext == ".docx":
        doc = Document(filepath)
        core = doc.core_properties
        meta = {
            "author": core.author,
            "category": core.category,
            "comments": core.comments,
            "created": str(core.created) if core.created else "",
            "last_modified_by": core.last_modified_by,
            "revision": core.revision,
            "title": core.title
        }
    return meta


def render_metadata_ui():
    st.markdown(
        f'<h2 class="classic-title" style="font-size:24px;">{t("meta_title")}</h2>', unsafe_allow_html=True)
    st.caption(t("meta_caption"))

    st.markdown('<div class="glass-panel">', unsafe_allow_html=True)

    uploaded_file = st.file_uploader(t("meta_upload"), type=["pdf", "docx"])

    if uploaded_file is not None:
        if st.button(t("meta_btn"), type="primary"):
            with st.spinner(t("meta_spin")):
                file_ext = os.path.splitext(uploaded_file.name)[1].lower()

                # save uploaded file to temp
                with tempfile.NamedTemporaryFile(delete=False, suffix=file_ext) as tmp_in:
                    tmp_in.write(uploaded_file.getvalue())
                    in_path = tmp_in.name

                out_path = in_path + "_cleaned" + file_ext

                try:
                    # 1. Extract metadata BEFORE scrubbing
                    original_meta = get_metadata_dict(in_path)

                    # 2. Scrub metadata
                    scrub_metadata(in_path, out_path)

                    # 3. Extract metadata AFTER scrubbing
                    cleaned_meta = get_metadata_dict(out_path)

                    st.success(t("meta_success"))

                    # 4. Show Before / After side-by-side
                    st.divider()
                    col1, col2 = st.columns(2)

                    with col1:
                        st.subheader("❌ Before (Original)")
                        st.json(original_meta)

                    with col2:
                        st.subheader("✅ After (Cleaned)")
                        st.json(cleaned_meta)

                    st.divider()

                    with open(out_path, "rb") as f:
                        cleaned_bytes = f.read()

                    mime_type = "application/pdf" if file_ext == ".pdf" else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                    file_name = f"cleaned_{uploaded_file.name}"

                    st.download_button(
                        label=t("meta_dl"),
                        data=cleaned_bytes,
                        file_name=file_name,
                        mime=mime_type,
                        type="primary"
                    )

                except Exception as e:
                    st.error(f"Error cleaning file: {str(e)}")
                finally:
                    if os.path.exists(in_path):
                        os.remove(in_path)
                    if os.path.exists(out_path):
                        os.remove(out_path)

    st.markdown('</div>', unsafe_allow_html=True)
