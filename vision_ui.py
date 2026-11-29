import streamlit as st
import cv2
import numpy as np
import pymupdf
import os
import tempfile

from ocr.preprocessor import preprocess_image
from ocr.engine import fix_orientation, extract_text_and_boxes
from ocr.mapper import map_findings_to_boxes
from ocr.burner import burn_boxes
from ocr.exporter import export_to_pdf, export_to_docx
from core.merger import scan_document
from utils.locales import t


def render_vision_ui():
    st.markdown(
        f'<h2 class="classic-title" style="font-size:24px;">{t("vis_title")}</h2>', unsafe_allow_html=True)
    st.caption(t("vis_caption"))

    st.markdown('<div class="glass-panel">', unsafe_allow_html=True)

    uploaded_file = st.file_uploader(
        t("vis_upload"), type=["png", "jpg", "jpeg", "pdf"])

    if uploaded_file is not None:
        if st.button(t("vis_btn"), type="primary"):
            with st.spinner(t("vis_spin")):
                # save uploaded file to temp
                with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(uploaded_file.name)[1]) as tmp:
                    tmp.write(uploaded_file.getvalue())
                    tmp_path = tmp.name

                try:
                    # handle pdf input by converting first page to image
                    if uploaded_file.name.lower().endswith(".pdf"):
                        doc = pymupdf.open(tmp_path)
                        page = doc.load_page(0)
                        pix = page.get_pixmap(dpi=200)
                        img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(
                            pix.h, pix.w, pix.n)
                        img = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
                        doc.close()

                        # save intermediate image for preprocessor
                        img_tmp_path = tmp_path + ".png"
                        cv2.imwrite(img_tmp_path, img)
                        original_img = cv2.imread(img_tmp_path)
                        processed_img = preprocess_image(img_tmp_path)
                        os.remove(img_tmp_path)
                    else:
                        original_img = cv2.imread(tmp_path)
                        processed_img = preprocess_image(tmp_path)

                    # run pipeline
                    processed_img = fix_orientation(processed_img)
                    text, words = extract_text_and_boxes(processed_img)

                    findings = scan_document(text, use_llm=False)
                    boxes = map_findings_to_boxes(text, words, findings)
                    redacted_img = burn_boxes(processed_img, boxes)

                    # export to pdf and docx
                    out_pdf_path = tmp_path + "_redacted.pdf"
                    out_docx_path = tmp_path + "_redacted.docx"

                    export_to_pdf(redacted_img, out_pdf_path)
                    export_to_docx(redacted_img, out_docx_path)

                    # read outputs for download
                    with open(out_pdf_path, "rb") as f:
                        pdf_bytes = f.read()
                    with open(out_docx_path, "rb") as f:
                        docx_bytes = f.read()

                    st.success(t("vis_success"))

                    # Show Before / After side-by-side
                    st.divider()
                    col1, col2 = st.columns(2)

                    with col1:
                        st.subheader("❌ Original Image")
                        st.image(cv2.cvtColor(original_img,
                                 cv2.COLOR_BGR2RGB), use_container_width=True)

                    with col2:
                        st.subheader("✅ Redacted Image")
                        st.image(cv2.cvtColor(redacted_img,
                                 cv2.COLOR_BGR2RGB), use_container_width=True)

                    st.divider()

                    col_dl1, col_dl2 = st.columns(2)
                    with col_dl1:
                        st.download_button(
                            t("vis_dl_pdf"), data=pdf_bytes, file_name="redacted_output.pdf", mime="application/pdf")
                    with col_dl2:
                        st.download_button(t("vis_dl_docx"), data=docx_bytes, file_name="redacted_output.docx",
                                           mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")

                except Exception as e:
                    st.error(f"Error processing file: {str(e)}")
                finally:
                    # cleanup temp files
                    if os.path.exists(tmp_path):
                        os.remove(tmp_path)
                    if os.path.exists(tmp_path + "_redacted.pdf"):
                        os.remove(tmp_path + "_redacted.pdf")
                    if os.path.exists(tmp_path + "_redacted.docx"):
                        os.remove(tmp_path + "_redacted.docx")

    st.markdown('</div>', unsafe_allow_html=True)
