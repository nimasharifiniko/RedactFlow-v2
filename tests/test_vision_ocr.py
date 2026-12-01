"""Regression tests for feature 2: Vision OCR.

Tesseract, Ollama (Local AI) and Streamlit are replaced by mocks, so the tests
need no running service, no Tesseract installation and no browser. The real
detectors, merger, mapper and burner are used.

Run from the project root with:  python -m pytest tests/test_vision_ocr.py -v
"""
import importlib
import inspect
import json
import os
import re
import sys
import types
import webbrowser
import zipfile
from pathlib import Path
from unittest.mock import MagicMock

import cv2
import numpy as np
import pytest

from ocr.burner import burn_boxes
from ocr.mapper import map_findings_to_boxes

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------------------
# Test helpers
# ---------------------------------------------------------------------------

CHAR_W, WORD_H, LINE_H, GAP = 9, 16, 40, 20


def fake_ocr(text):
    """Give every word of `text` a synthetic, well separated box on a white image.

    Returns (words, image). The words have the same format as the ones from
    ocr.engine.extract_text_and_boxes().
    """
    words = []
    for row, line in enumerate(text.split("\n")):
        x = 20
        for token in line.split():
            width = CHAR_W * len(token)
            words.append({"text": token, "x": x, "y": 20 + row * LINE_H,
                          "w": width, "h": WORD_H})
            x += width + GAP
    width = max(w["x"] + w["w"] for w in words) + 40
    height = 20 + (text.count("\n") + 1) * LINE_H + 20
    return words, np.full((height, width, 3), 255, np.uint8)


class FakeUpload:
    """Looks like the object returned by st.file_uploader."""

    def __init__(self, image, name="scan.png"):
        ok, buffer = cv2.imencode(".png", image)
        assert ok
        self._data = buffer.tobytes()
        self.name = name
        self.size = len(self._data)

    def getvalue(self):
        return self._data


class FakeOllama:
    """Replaces the OpenAI client that detectors.llm_detector uses for Ollama."""

    def __init__(self, entities=()):
        self.entities = list(entities)
        self.calls = 0
        self.chat = types.SimpleNamespace(
            completions=types.SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls += 1
        message = types.SimpleNamespace(content=json.dumps({"entities": self.entities}))
        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=message)])


def make_fake_streamlit():
    st = MagicMock(name="streamlit")
    st.session_state = {}
    st.columns.side_effect = lambda spec: [
        MagicMock() for _ in range(spec if isinstance(spec, int) else len(spec))]
    st.button.return_value = False
    st.file_uploader.return_value = None
    return st


def is_black(image, word):
    region = image[word["y"]:word["y"] + word["h"], word["x"]:word["x"] + word["w"]]
    return bool((region.sum(axis=2) == 0).all())


def is_untouched(image, word):
    region = image[word["y"]:word["y"] + word["h"], word["x"]:word["x"] + word["w"]]
    return bool((region == 255).all())


def burned_texts(image, words):
    return [w["text"] for w in words if is_black(image, w)]


@pytest.fixture
def vision(monkeypatch):
    """vision_ui imported against a fake Streamlit and a fake PDF/DOCX exporter."""
    exporter = types.ModuleType("ocr.exporter")

    def export_to_pdf(image, output_path):
        Path(output_path).write_bytes(b"%PDF-fake")

    def export_to_docx(image, output_path):
        Path(output_path).write_bytes(b"PK-fake")

    exporter.export_to_pdf = export_to_pdf
    exporter.export_to_docx = export_to_docx

    monkeypatch.setitem(sys.modules, "streamlit", make_fake_streamlit())
    monkeypatch.setitem(sys.modules, "ocr.exporter", exporter)
    monkeypatch.delitem(sys.modules, "vision_ui", raising=False)

    module = importlib.import_module("vision_ui")
    yield module
    sys.modules.pop("vision_ui", None)


def install_pipeline(vision, monkeypatch, text, entities=()):
    """Mock Tesseract and Ollama for `text`. Returns (ollama, words, image, ocr_calls)."""
    from detectors import llm_detector

    words, image = fake_ocr(text)
    ollama = FakeOllama(entities)
    ocr_calls = []

    def fake_extract(img):
        ocr_calls.append(1)
        return text, words

    monkeypatch.setattr(llm_detector, "client", ollama)
    monkeypatch.setattr(vision, "preprocess_image", lambda path: cv2.imread(path))
    monkeypatch.setattr(vision, "fix_orientation", lambda img: img)
    monkeypatch.setattr(vision, "extract_text_and_boxes", fake_extract)
    return ollama, words, image, ocr_calls


def run_ocr(vision, monkeypatch, text, use_llm, entities=()):
    ollama, words, image, _ = install_pipeline(vision, monkeypatch, text, entities)
    result = vision._run_ocr(FakeUpload(image), use_llm)
    return result, words, ollama


# ---------------------------------------------------------------------------
# Problem 1: every category is detected, mapped and burned
# ---------------------------------------------------------------------------

PERSON_ENTITY = {"type": "PERSON", "text": "Alice Smith"}
ADDRESS_ENTITY = {"type": "ADDRESS", "text": "12 Baker Street, London"}

CATEGORY_CASES = [
    # category, OCR text, entities returned by the mocked Ollama, words that must be burned
    ("EMAIL", "Contact: alice.smith@gmail.com", [],
     ["alice.smith@gmail.com"]),
    ("PHONE", "Phone: +1 (555) 123-4567", [],
     ["+1", "(555)", "123-4567"]),
    ("IBAN", "IBAN: DE89 3704 0044 0532 0130 00", [],
     ["DE89", "3704", "0044", "0532", "0130", "00"]),
    ("CREDIT_CARD", "Card: 4532 0151 1283 0366", [],   # a valid Luhn test number
     ["4532", "0151", "1283", "0366"]),
    ("NATIONAL_ID", "کد ملی: 0012345679", [],
     ["0012345679"]),
    ("IP_ADDRESS", "Server: 192.168.1.10", [],
     ["192.168.1.10"]),
    ("PERSON", "Client: Alice Smith", [PERSON_ENTITY],
     ["Alice", "Smith"]),
    ("ADDRESS", "Address: 12 Baker Street, London", [ADDRESS_ENTITY],
     ["12", "Baker", "Street,", "London"]),
]


@pytest.mark.parametrize("category, text, entities, expected", CATEGORY_CASES,
                         ids=[c[0] for c in CATEGORY_CASES])
def test_each_category_is_detected_mapped_and_burned(
        vision, monkeypatch, category, text, entities, expected):
    # Local AI is on for every case; the regex categories do not need it
    result, words, _ = run_ocr(vision, monkeypatch, text, True, entities)

    assert category in {f["type"] for f in result["findings"]}

    output = vision._build_output(result, {category})

    assert output["unmapped"] == []
    assert burned_texts(output["redacted"], words) == expected
    # the label words and everything else stay untouched
    for word in words:
        if word["text"] not in expected:
            assert is_untouched(output["redacted"], word), word["text"]


def test_invalid_luhn_card_is_not_detected_and_not_burned(vision, monkeypatch):
    # 4532 1234 5678 9010 (from the manual test image) fails the Luhn checksum
    text = "Card: 4532 1234 5678 9010"
    result, words, _ = run_ocr(vision, monkeypatch, text, True)

    assert result["findings"] == []
    output = vision._build_output(result, {"CREDIT_CARD"})
    assert output["boxes"] == []
    assert np.array_equal(output["redacted"], result["processed"])


# ---------------------------------------------------------------------------
# The "Enable Local AI" switch reaches the OCR pipeline
# ---------------------------------------------------------------------------

def test_local_ai_off_never_calls_ollama_and_finds_no_person(vision, monkeypatch):
    text = "Client: Alice Smith\nEmail: alice.smith@gmail.com"
    result, words, ollama = run_ocr(vision, monkeypatch, text, False, [PERSON_ENTITY])

    assert ollama.calls == 0
    assert {f["type"] for f in result["findings"]} == {"EMAIL"}
    assert result["use_llm"] is False


def test_local_ai_on_finds_the_person(vision, monkeypatch):
    text = "Client: Alice Smith\nEmail: alice.smith@gmail.com"
    result, words, ollama = run_ocr(vision, monkeypatch, text, True, [PERSON_ENTITY])

    assert ollama.calls == 1
    assert {f["type"] for f in result["findings"]} == {"PERSON", "EMAIL"}
    assert result["use_llm"] is True


def test_vision_ui_requires_the_ai_switch_argument(vision):
    parameter = inspect.signature(vision.render_vision_ui).parameters["use_llm"]
    assert parameter.default is inspect.Parameter.empty


def test_app_passes_the_ai_switch_to_the_vision_tab():
    source = (PROJECT_ROOT / "app.py").read_text(encoding="utf-8")
    assert re.search(r"render_vision_ui\(\s*active_types\s*,\s*use_llm\s*\)", source)


# ---------------------------------------------------------------------------
# Independent category selection / disabled categories stay unredacted
# ---------------------------------------------------------------------------

MIXED_TEXT = (
    "Name: Alice Smith\n"
    "Email: alice.smith@gmail.com\n"
    "Card: 4532 0151 1283 0366\n"
    "Phone: +1 (555) 123-4567"
)
MIXED_WORDS = {
    "PERSON": ["Alice", "Smith"],
    "EMAIL": ["alice.smith@gmail.com"],
    "CREDIT_CARD": ["4532", "0151", "1283", "0366"],
    "PHONE": ["+1", "(555)", "123-4567"],
}


@pytest.mark.parametrize("selected", [
    {"EMAIL"},
    {"CREDIT_CARD"},
    {"PERSON", "PHONE"},
    {"PERSON", "EMAIL", "CREDIT_CARD", "PHONE"},
])
def test_only_the_selected_categories_are_burned(vision, monkeypatch, selected):
    result, words, _ = run_ocr(vision, monkeypatch, MIXED_TEXT, True, [PERSON_ENTITY])
    output = vision._build_output(result, selected)

    expected = [w for w in words
                if any(w["text"] in MIXED_WORDS[c] for c in selected)]
    assert burned_texts(output["redacted"], words) == [w["text"] for w in expected]


def test_unchecking_one_category_leaves_only_that_one_visible(vision, monkeypatch):
    result, words, _ = run_ocr(vision, monkeypatch, MIXED_TEXT, True, [PERSON_ENTITY])
    everything_but_cards = {"PERSON", "EMAIL", "PHONE"}

    output = vision._build_output(result, everything_but_cards)

    for word in words:
        if word["text"] in MIXED_WORDS["CREDIT_CARD"]:
            assert is_untouched(output["redacted"], word)
        elif any(word["text"] in MIXED_WORDS[c] for c in everything_but_cards):
            assert is_black(output["redacted"], word)


def test_nothing_selected_burns_nothing(vision, monkeypatch):
    result, _, _ = run_ocr(vision, monkeypatch, MIXED_TEXT, True, [PERSON_ENTITY])

    output = vision._build_output(result, set())

    assert output["boxes"] == []
    assert np.array_equal(output["redacted"], result["processed"])


# ---------------------------------------------------------------------------
# Mapping text offsets to image coordinates
# ---------------------------------------------------------------------------

def test_mapper_returns_exactly_the_boxes_of_the_overlapping_words():
    text = "Client: Alice Smith\nEmail: a@b.com"
    words, _ = fake_ocr(text)
    start = text.index("Alice")
    finding = {"type": "PERSON", "start": start, "end": start + len("Alice Smith")}

    boxes = map_findings_to_boxes(text, words, [finding])

    expected = [w for w in words if w["text"] in ("Alice", "Smith")]
    assert [(b["x"], b["y"], b["w"], b["h"]) for b in boxes] == \
           [(w["x"], w["y"], w["w"], w["h"]) for w in expected]


def test_mapper_maps_only_the_word_that_overlaps():
    text = "Client: Alice Smith"
    words, _ = fake_ocr(text)
    start = text.index("Smith")

    boxes = map_findings_to_boxes(
        text, words, [{"type": "PERSON", "start": start, "end": start + 5}])

    assert len(boxes) == 1
    smith = next(w for w in words if w["text"] == "Smith")
    assert (boxes[0]["x"], boxes[0]["y"]) == (smith["x"], smith["y"])


def test_mapper_returns_nothing_for_a_word_without_a_box():
    text = "Email: a@b.com"
    words, _ = fake_ocr(text)
    words = [w for w in words if w["text"] != "a@b.com"]   # Tesseract dropped it
    start = text.index("a@b.com")

    boxes = map_findings_to_boxes(
        text, words, [{"type": "EMAIL", "start": start, "end": len(text)}])

    assert boxes == []


# ---------------------------------------------------------------------------
# Pixel burning
# ---------------------------------------------------------------------------

def test_burner_covers_the_box_with_padding_and_leaves_the_rest():
    image = np.full((100, 200, 3), 255, np.uint8)
    box = {"x": 50, "y": 40, "w": 60, "h": 16}

    burned = burn_boxes(image, [box], padding=3)

    assert (burned[40:56, 50:110] == 0).all()           # the text area
    assert (burned[37:59, 47:113] == 0).all()           # plus the padding
    assert (burned[:36, :] == 255).all()                # above
    assert (burned[60:, :] == 255).all()                # below
    assert (burned[:, :46] == 255).all()                # left
    assert (burned[:, 114:] == 255).all()               # right
    assert (image == 255).all()                         # the input is not modified


def test_burner_clips_boxes_at_the_image_border():
    image = np.full((50, 50, 3), 255, np.uint8)

    burned = burn_boxes(image, [{"x": 0, "y": 0, "w": 60, "h": 60}])

    assert burned.shape == image.shape
    assert (burned == 0).all()


def test_burner_without_boxes_returns_an_identical_copy():
    image = np.full((20, 20, 3), 255, np.uint8)

    burned = burn_boxes(image, [])

    assert np.array_equal(burned, image)
    assert burned is not image


# ---------------------------------------------------------------------------
# Findings that cannot be located are reported, not ignored
# ---------------------------------------------------------------------------

def test_low_confidence_word_is_dropped_by_the_engine(monkeypatch):
    """ocr.engine only keeps words with confidence > 30, but the text keeps them all."""
    from ocr import engine

    data = {
        "text": ["Email:", "a@b.com"],
        "conf": ["96", "12"],
        "left": [10, 100], "top": [10, 10], "width": [60, 70], "height": [16, 16],
    }
    monkeypatch.setattr(engine.pytesseract, "image_to_data", lambda *a, **k: data)
    monkeypatch.setattr(engine.pytesseract, "image_to_string", lambda *a, **k: "Email: a@b.com\n")

    text, words = engine.extract_text_and_boxes(np.zeros((40, 200, 3), np.uint8))

    assert "a@b.com" in text
    assert [w["text"] for w in words] == ["Email:"]


def test_finding_without_a_box_is_reported_as_not_burned(vision, monkeypatch):
    text = "Email: a@b.com"
    ollama, words, image, _ = install_pipeline(vision, monkeypatch, text)
    visible_words = [w for w in words if w["text"] != "a@b.com"]
    monkeypatch.setattr(vision, "extract_text_and_boxes", lambda img: (text, visible_words))

    result = vision._run_ocr(FakeUpload(image), False)
    output = vision._build_output(result, {"EMAIL"})

    assert [f["type"] for f in output["unmapped"]] == ["EMAIL"]
    assert output["boxes"] == []

    vision._render_results(result, {"EMAIL"}, "scan.png:1", False)
    warnings = [str(call.args[0]) for call in vision.st.warning.call_args_list]
    assert any("NOT burned" in message for message in warnings)


def test_located_findings_produce_no_warning(vision, monkeypatch):
    result, _, _ = run_ocr(vision, monkeypatch, "Email: a@b.com", False)

    vision._render_results(result, {"EMAIL"}, "scan.png:1", False)

    vision.st.warning.assert_not_called()


def test_warning_when_the_ai_switch_changed_after_the_analysis(vision, monkeypatch):
    result, _, _ = run_ocr(vision, monkeypatch, "Email: a@b.com", False)

    vision._render_results(result, {"EMAIL"}, "scan.png:1", True)

    warnings = [str(call.args[0]) for call in vision.st.warning.call_args_list]
    assert any("Local AI" in message for message in warnings)


# ---------------------------------------------------------------------------
# The Streamlit tab end to end
# ---------------------------------------------------------------------------

def run_ui(vision, upload, active_types, use_llm, analyze):
    st = vision.st
    st.file_uploader.return_value = upload
    st.button.return_value = analyze
    vision.render_vision_ui(active_types, use_llm)


def test_ui_burns_the_person_when_ai_is_on_and_reacts_to_checkboxes(vision, monkeypatch):
    text = "Client: Alice Smith\nEmail: alice.smith@gmail.com"
    ollama, words, image, ocr_calls = install_pipeline(vision, monkeypatch, text, [PERSON_ENTITY])
    upload = FakeUpload(image)
    st = vision.st

    # click "Redact Image" with everything ticked
    run_ui(vision, upload, {"PERSON", "EMAIL"}, True, analyze=True)
    original, redacted = (call.args[0] for call in st.image.call_args_list[-2:])
    assert (original == 255).all()                       # the original image is shown untouched
    assert burned_texts(redacted, words) == ["Alice", "Smith", "alice.smith@gmail.com"]
    assert ollama.calls == 1 and len(ocr_calls) == 1

    # untick Names: Streamlit reruns the script without a button click
    st.image.reset_mock()
    run_ui(vision, upload, {"EMAIL"}, True, analyze=False)
    redacted = st.image.call_args_list[-1].args[0]
    assert burned_texts(redacted, words) == ["alice.smith@gmail.com"]
    assert ollama.calls == 1 and len(ocr_calls) == 1     # no new OCR, no new AI call

    # untick everything
    st.image.reset_mock()
    run_ui(vision, upload, set(), True, analyze=False)
    assert burned_texts(st.image.call_args_list[-1].args[0], words) == []


def test_ui_shows_an_error_and_keeps_no_result_for_a_broken_image(vision, monkeypatch):
    install_pipeline(vision, monkeypatch, "Email: a@b.com")
    broken = FakeUpload(np.zeros((10, 10, 3), np.uint8))
    broken._data = b"this is not an image"
    broken.size = len(broken._data)

    run_ui(vision, broken, {"EMAIL"}, False, analyze=True)

    vision.st.error.assert_called_once()
    assert "could not be read" in str(vision.st.error.call_args.args[0])
    assert vision._RESULT_KEY not in vision.st.session_state


# ---------------------------------------------------------------------------
# Problem 2: nothing is downloaded or opened automatically
# ---------------------------------------------------------------------------

def test_processing_only_renders_explicit_download_buttons(vision, monkeypatch):
    text = "Client: Alice Smith\nEmail: alice.smith@gmail.com"
    _, _, image, _ = install_pipeline(vision, monkeypatch, text, [PERSON_ENTITY])
    st = vision.st

    run_ui(vision, FakeUpload(image), {"PERSON", "EMAIL"}, True, analyze=True)

    # exactly two buttons: PDF and DOCX, each carrying the file bytes
    assert st.download_button.call_count == 2
    mimes = {call.kwargs["mime"] for call in st.download_button.call_args_list}
    assert "application/pdf" in mimes
    assert any(m.endswith("wordprocessingml.document") for m in mimes)
    for call in st.download_button.call_args_list:
        assert isinstance(call.kwargs["data"], bytes) and call.kwargs["data"]

    # no other way of starting a download or opening a page
    st.link_button.assert_not_called()
    st.html.assert_not_called()
    assert st.components.mock_calls == []
    for call in st.markdown.call_args_list:
        html = str(call.args[0]).lower()
        for forbidden in ("<script", "<a ", "href", "download", "window."):
            assert forbidden not in html, html


FORBIDDEN_SOURCE_PATTERNS = [
    "webbrowser", "startfile", "window.open", "window.location", "components.html",
    "link_button", "st.html(", "<script", ".click()", "location.href", "http://localhost",
]


@pytest.mark.parametrize("relative_path", ["vision_ui.py", "ocr/exporter.py"])
def test_source_has_no_automatic_download_or_open_mechanism(relative_path):
    path = PROJECT_ROOT / relative_path
    if not path.exists():
        pytest.skip(f"{relative_path} not found")
    source = path.read_text(encoding="utf-8")

    for pattern in FORBIDDEN_SOURCE_PATTERNS:
        assert pattern not in source, f"{relative_path} contains {pattern!r}"


def test_real_exporters_write_files_and_open_nothing(tmp_path, monkeypatch):
    pytest.importorskip("fitz")
    pytest.importorskip("docx")
    from ocr.exporter import export_to_docx, export_to_pdf

    def forbidden(*args, **kwargs):
        raise AssertionError("the exporter must not open anything")

    monkeypatch.setattr(webbrowser, "open", forbidden)
    monkeypatch.setattr(os, "startfile", forbidden, raising=False)
    image = np.full((80, 120, 3), 255, np.uint8)

    pdf_path = tmp_path / "out.pdf"
    docx_path = tmp_path / "out.docx"
    export_to_pdf(image, str(pdf_path))
    export_to_docx(image, str(docx_path))

    assert pdf_path.read_bytes().startswith(b"%PDF")
    with zipfile.ZipFile(docx_path) as archive:
        assert "word/document.xml" in archive.namelist()