import pytest

from detectors.regex_detector import (
    detect_structured_pii,
    iban_check,
    iranian_national_id_check,
    luhn_check,
)


def test_iban_validation():
    # یک شبا معتبر آلمانی (فیک ولی معتبر ریاضی)
    valid_iban = "DE89370400440532013000"
    invalid_iban = "DE89370400440532013001"  # آخرین رقم تغییر دادم

    assert iban_check(valid_iban) is True
    assert iban_check(invalid_iban) is False


def test_luhn_validation():
    valid_card = "4012 8888 8888 1881"
    invalid_card = "4012 8888 8888 1882"

    assert luhn_check(valid_card) is True
    assert luhn_check(invalid_card) is False


def test_detect_structured_pii():
    sample_text = (
        "Contact me at info@redactflow.local or call +4915123456789. "
        "My IBAN is DE89 3704 0044 0532 0130 00."
    )

    findings = detect_structured_pii(sample_text)

    found_types = [item["type"] for item in findings]

    assert "EMAIL" in found_types
    assert "PHONE" in found_types
    assert "IBAN" in found_types
    assert len(findings) == 3


# ---------------------------------------------------------------------------
# Regression tests: Iranian national ID must not be classified as PHONE
# ---------------------------------------------------------------------------

PERSIAN_PHONE = "۰۹۱۲۳۴۵۶۷۸۹"
NATIONAL_ID = "0012345679"  # passes the national-ID checksum
PERSIAN_DOC = f"شماره تماس: {PERSIAN_PHONE}\nکد ملی: {NATIONAL_ID}"


def _scan(text):
    """The same path app.py uses: regex + merger (without the LLM).

    Imported here so the pure-regex tests above do not depend on the LLM module.
    """
    from core.merger import scan_document

    return scan_document(text, use_llm=False)


def _types_by_text(findings):
    return {item["text"]: item["type"] for item in findings}


def _redact(text, findings, active_types):
    """Mirror of the app.py logic: keep only the checked types, then mask them."""
    selected = [f for f in findings if f["type"] in active_types]
    for item in sorted(selected, key=lambda f: f["start"], reverse=True):
        text = text[:item["start"]] + f"[{item['type']}]" + text[item["end"]:]
    return text


def test_national_id_checksum():
    assert iranian_national_id_check("0012345679") is True
    assert iranian_national_id_check("0012345678") is False   # wrong check digit
    assert iranian_national_id_check("1111111111") is False   # repeated digit
    assert iranian_national_id_check("12345") is False        # wrong length
    assert iranian_national_id_check("00123456ab") is False   # not digits


def test_a_persian_mobile_is_phone():
    findings = _scan(f"شماره تماس: {PERSIAN_PHONE}")

    assert _types_by_text(findings) == {PERSIAN_PHONE: "PHONE"}


def test_b_national_id_is_national_id():
    findings = _scan(f"کد ملی: {NATIONAL_ID}")

    assert _types_by_text(findings) == {NATIONAL_ID: "NATIONAL_ID"}


def test_c_both_in_one_document_with_correct_types():
    raw = detect_structured_pii(PERSIAN_DOC)
    merged = _scan(PERSIAN_DOC)

    for findings in (raw, merged):
        assert _types_by_text(findings) == {
            PERSIAN_PHONE: "PHONE",
            NATIONAL_ID: "NATIONAL_ID",
        }
        assert len(findings) == 2  # the national ID is not reported twice


def test_d_checkboxes_work_independently():
    findings = _scan(PERSIAN_DOC)

    # PHONE unchecked, NATIONAL_ID checked
    redacted = _redact(PERSIAN_DOC, findings, {"NATIONAL_ID"})
    assert PERSIAN_PHONE in redacted
    assert NATIONAL_ID not in redacted

    # NATIONAL_ID unchecked, PHONE checked
    redacted = _redact(PERSIAN_DOC, findings, {"PHONE"})
    assert NATIONAL_ID in redacted
    assert PERSIAN_PHONE not in redacted

    # both checked
    redacted = _redact(PERSIAN_DOC, findings, {"PHONE", "NATIONAL_ID"})
    assert PERSIAN_PHONE not in redacted
    assert NATIONAL_ID not in redacted

    # nothing checked
    assert _redact(PERSIAN_DOC, findings, set()) == PERSIAN_DOC


@pytest.mark.parametrize("phone", [
    "+1 (555) 123-4567",
    "+4915123456789",
    "+98 912 345 6789",
    "+989123456789",
    "00989123456789",
    "09123456789",       # Iranian mobile, English digits
    PERSIAN_PHONE,       # Iranian mobile, Persian digits
    "5551234567",        # bare 10-digit US number (fails the national-ID checksum)
    "9123456780",        # Iranian mobile written without the leading 0
])
def test_e_phone_formats_still_detected_as_phone(phone):
    findings = _scan(f"Call me: {phone}")

    assert [item["type"] for item in findings] == ["PHONE"]
    assert findings[0]["text"] == phone


@pytest.mark.parametrize("text", [
    "کد ملی: ۰۰۱۲۳۴۵۶۷۹",       # Persian digits
    "کد ملی: 0012345679",
    "شماره ملی 0012345679",
    "National ID: 0012345679",
    "0012345679",                # no label needed when the checksum is valid
])
def test_national_id_variants_with_valid_checksum(text):
    findings = _scan(text)

    assert [item["type"] for item in findings] == ["NATIONAL_ID"]


@pytest.mark.parametrize("text", [
    "کد ملی: 1234567890",              # a made-up ID that fails the checksum
    "کد ملی: ۱۲۳۴۵۶۷۸۹۰",             # Persian digits
    "کد‌ملی: 1234567890",         # label written with a half-space (ZWNJ)
    "کدملی 1234567890",
    "شماره ملی: 1234567890",
    "كد ملي: 1234567890",              # Arabic letters ك and ي instead of Persian ک and ی
    "National ID: 1234567890",
    "national code: 1234567890",
    "کد ملی: 9123456780",              # labeled, even though it looks like a mobile number
])
def test_label_marks_number_as_national_id_even_if_checksum_fails(text):
    findings = _scan(text)

    assert [item["type"] for item in findings] == ["NATIONAL_ID"]


def test_unlabeled_number_that_fails_checksum_stays_phone():
    # Known limitation: a bare 10-digit number without a label and with a wrong checksum
    # cannot be told apart from a phone number, so it keeps the old behaviour (PHONE).
    findings = _scan("1234567890")

    assert [item["type"] for item in findings] == ["PHONE"]


def test_unlabeled_mobile_shaped_number_stays_phone_even_if_checksum_passes():
    # 9123456787 passes the checksum but starts with 9 like an Iranian mobile number
    assert iranian_national_id_check("9123456787") is True

    findings = _scan("9123456787")

    assert [item["type"] for item in findings] == ["PHONE"]


def test_other_detectors_are_unchanged_next_to_national_id():
    text = (
        f"کد ملی: {NATIONAL_ID}\n"
        "ایمیل: ali@example.com\n"
        "SSN: 123-45-6789\n"
        "IBAN: DE89 3704 0044 0532 0130 00"
    )

    types = {item["text"]: item["type"] for item in _scan(text)}

    assert types[NATIONAL_ID] == "NATIONAL_ID"
    assert types["ali@example.com"] == "EMAIL"
    assert types["123-45-6789"] == "NATIONAL_ID"
    assert types["DE89 3704 0044 0532 0130 00"] == "IBAN"