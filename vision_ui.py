import os
import tempfile

import cv2
import numpy as np
import pymupdf
import streamlit as st

from core.merger import scan_document
from ocr.burner import burn_boxes
from ocr.engine import extract_text_and_boxes, fix_orientation
from ocr.exporter import export_to_docx, export_to_pdf
from ocr.mapper import map_findings_to_boxes
from ocr.preprocessor import preprocess_image
from utils.locales import t

# Keys used in st.session_state.
# The slow part (OCR + PII detection) runs once per upload and is stored here.
# Filtering by the sidebar checkboxes, burning and exporting are cheap and are
# recomputed on every rerun, so the result reacts instantly to the checkboxes.
_RESULT_KEY = "vision_result"
_FILE_KEY = "vision_file_key"
_OUTPUT_KEY = "vision_output"

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _to_rgb(img: np.ndarray) -> np.ndarray:
    """Convert an OpenCV image (grayscale or BGR) to RGB for st.image."""
    if img.ndim == 2:
        return cv2.cvtColor(img, cv2.COLOR_GRAY2RGB)
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)


def _clear_state() -> None:
    for key in (_RESULT_KEY, _FILE_KEY, _OUTPUT_KEY):
        st.session_state.pop(key, None)


def _run_ocr(uploaded_file, use_llm: bool) -> dict:
    """Slow step: load the file, preprocess, OCR and detect PII.

    use_llm: the "Enable Local AI (Ollama)" switch. Without it only the regex
    detectors run, so names and addresses are never found.

    Returns everything needed to burn and export later. Nothing is filtered
    here, so the checkboxes can change afterwards without re-running OCR.
    """
    with tempfile.TemporaryDirectory() as tmp_dir:
        suffix = os.path.splitext(uploaded_file.name)[1].lower()
        src_path = os.path.join(tmp_dir, "input" + suffix)
        with open(src_path, "wb") as f:
            f.write(uploaded_file.getvalue())

        if suffix == ".pdf":
            # PDF input: only the first page is converted to an image.
            doc = pymupdf.open(src_path)
            try:
                pix = doc.load_page(0).get_pixmap(dpi=200, alpha=False)
                rgb = np.frombuffer(pix.samples, dtype=np.uint8).reshape(
                    pix.h, pix.w, pix.n)
                original_img = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
            finally:
                doc.close()

            # the preprocessor reads from a file path, so save the page first
            img_path = os.path.join(tmp_dir, "page.png")
            cv2.imwrite(img_path, original_img)
            processed_img = preprocess_image(img_path)
        else:
            original_img = cv2.imread(src_path)
            if original_img is None:
                raise ValueError(
                    "The image could not be read. Is the file damaged?")
            processed_img = preprocess_image(src_path)

    processed_img = fix_orientation(processed_img)
    text, words = extract_text_and_boxes(processed_img)
    findings = scan_document(text, use_llm=use_llm)

    return {
        "original": original_img,
        "processed": processed_img,
        "text": text,
        "words": words,
        "findings": findings,
        "use_llm": use_llm,
    }


def _build_output(result: dict, active_types: set) -> dict:
    """Fast step: keep only the checked PII types, burn them and export."""
    selected = [f for f in result["findings"] if f["type"] in active_types]

    # only the filtered findings reach the mapper, so unchecked types are not burned
    boxes = map_findings_to_boxes(result["text"], result["words"], selected)
    redacted_img = burn_boxes(result["processed"], boxes)

    unmapped = [
        f for f in selected
        if not map_findings_to_boxes(result["text"], result["words"], [f])
    ]

    with tempfile.TemporaryDirectory() as tmp_dir:
        pdf_path = os.path.join(tmp_dir, "redacted.pdf")
        docx_path = os.path.join(tmp_dir, "redacted.docx")
        export_to_pdf(redacted_img, pdf_path)
        export_to_docx(redacted_img, docx_path)
        with open(pdf_path, "rb") as f:
            pdf_bytes = f.read()
        with open(docx_path, "rb") as f:
            docx_bytes = f.read()

    return {
        "selected": selected,
        "boxes": boxes,
        "unmapped": unmapped,
        "redacted": redacted_img,
        "pdf": pdf_bytes,
        "docx": docx_bytes,
    }


def _get_output(result: dict, active_types: set, file_key: str) -> dict:
    """Rebuild the output only when the file or the checked types changed."""
    signature = (file_key, tuple(sorted(active_types)))
    cached = st.session_state.get(_OUTPUT_KEY)
    if cached is not None and cached["signature"] == signature:
        return cached["data"]

    data = _build_output(result, active_types)
    st.session_state[_OUTPUT_KEY] = {"signature": signature, "data": data}
    return data


def _render_results(result: dict, active_types: set, file_key: str,
                    use_llm: bool) -> None:
    try:
        output = _get_output(result, active_types, file_key)
    except Exception as e:
        st.error(f"Error processing file: {e}")
        return

    st.success(t("vis_success"))

    if result["use_llm"] != use_llm:
        st.warning("The Local AI (Ollama) setting changed after the analysis. "
                   "Run the analysis again to apply it.")

    total_found = len(result["findings"])
    c1, c2, c3 = st.columns(3)
    c1.metric("PII found", total_found)
    c2.metric("Selected in sidebar", len(output["selected"]))
    c3.metric("Boxes burned", len(output["boxes"]))

    if not active_types:
        st.info("No PII type is selected in the sidebar, so nothing was burned.")
    elif total_found and not output["selected"]:
        st.info("PII was found, but none of it matches the selected types, "
                "so nothing was burned.")

    if output["unmapped"]:
        st.warning(
            f"{len(output['unmapped'])} detected item(s) could not be located "
            "on the image and were NOT burned. Check the list below and the "
            "redacted image before sharing it.")

    # Before / After side by side
    st.divider()
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("❌ Original Image")
        st.image(_to_rgb(result["original"]), use_container_width=True)
    with col2:
        st.subheader("✅ Redacted Image")
        st.image(_to_rgb(output["redacted"]), use_container_width=True)

    st.divider()
    col_dl1, col_dl2 = st.columns(2)
    with col_dl1:
        st.download_button(
            t("vis_dl_pdf"), data=output["pdf"],
            file_name="redacted_output.pdf", mime="application/pdf",
            key="vision_dl_pdf")
    with col_dl2:
        st.download_button(
            t("vis_dl_docx"), data=output["docx"],
            file_name="redacted_output.docx", mime=DOCX_MIME,
            key="vision_dl_docx")

    if result["findings"]:
        with st.expander("Detected items"):
            unmapped_ids = {id(f) for f in output["unmapped"]}

            def status(f):
                if f["type"] not in active_types:
                    return "—"
                return "⚠️ not located" if id(f) in unmapped_ids else "✅"

            rows = [
                {
                    "Type": f["type"],
                    "Text": f["text"],
                    "Confidence": f.get("confidence", ""),
                    "Burned": status(f),
                }
                for f in result["findings"]
            ]
            st.dataframe(rows, hide_index=True)


def render_vision_ui(active_types, use_llm) -> None:
    """Vision OCR tab.

    active_types: the set of PII types ticked in the sidebar. Only these types
    are burned. An empty set means that no pixels are burned at all.
    use_llm: the "Enable Local AI (Ollama)" switch from the sidebar. It is
    required (no default) so that it cannot be forgotten by the caller.
    """
    use_llm = bool(use_llm)
    active_types = set(active_types or [])

    st.markdown(
        f'<h2 class="classic-title" style="font-size:24px;">{t("vis_title")}</h2>',
        unsafe_allow_html=True)
    st.caption(t("vis_caption"))

    st.markdown('<div class="glass-panel">', unsafe_allow_html=True)

    uploaded_file = st.file_uploader(
        t("vis_upload"), type=["png", "jpg", "jpeg", "pdf"])

    if uploaded_file is None:

        _clear_state()
    else:
        file_key = f"{uploaded_file.name}:{uploaded_file.size}"

        if st.session_state.get(_FILE_KEY) != file_key:
            _clear_state()

        if st.button(t("vis_btn"), type="primary"):
            with st.spinner(t("vis_spin")):
                try:
                    st.session_state[_RESULT_KEY] = _run_ocr(
                        uploaded_file, use_llm)
                    st.session_state[_FILE_KEY] = file_key
                    st.session_state.pop(_OUTPUT_KEY, None)
                except Exception as e:
                    _clear_state()
                    st.error(f"Error processing file: {e}")

        result = st.session_state.get(_RESULT_KEY)
        if result is not None and st.session_state.get(_FILE_KEY) == file_key:
            _render_results(result, active_types, file_key, use_llm)

    st.markdown('</div>', unsafe_allow_html=True)
