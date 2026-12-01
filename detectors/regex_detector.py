import re

def normalize_digits(text):
    translation_table = str.maketrans(
        "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩",
        "01234567890123456789"
    )
    return text.translate(translation_table)


def luhn_check(card_number):
    cleaned = "".join(card_number.split())
    if not cleaned.isdigit():
        return False
    digits = [int(d) for d in cleaned]
    odd_digits = digits[-1::-2]
    even_digits = digits[-2::-2]
    total = sum(odd_digits)
    for d in even_digits:
        total += sum(divmod(d * 2, 10))
    return total % 10 == 0


def iban_check(iban_str):
    cleaned = "".join(iban_str.split()).upper()
    if len(cleaned) < 4:
        return False
    rearranged = cleaned[4:] + cleaned[:4]
    num_str = ""
    for char in rearranged:
        if char.isdigit():
            num_str += char
        elif char.isalpha():
            num_str += str(ord(char) - ord("A") + 10)
        else:
            return False
    try:
        return int(num_str) % 97 == 1
    except ValueError:
        return False


def iranian_national_id_check(code):
    """Checksum of the Iranian national ID (کد ملی): 10 digits, last one is a check digit."""
    if len(code) != 10 or not code.isdigit():
        return False
    if len(set(code)) == 1:  
        return False
    total = sum(int(d) * (10 - i) for i, d in enumerate(code[:9]))
    remainder = total % 11
    expected = remainder if remainder < 2 else 11 - remainder
    return int(code[9]) == expected



NATIONAL_ID_LABEL = re.compile(
    r"(?:[کك]د[\s‌]*مل[یي]|شماره[\s‌]*مل[یي]|national[\s_-]*(?:id|code))[^\d]{0,8}$",
    re.IGNORECASE,
)


def is_national_id_candidate(norm_text, start, end):
    """Decide if a bare 10-digit number is an Iranian national ID (and not a phone number).

    A bare 10-digit number can be either, so the phone and national-ID detectors both
    call this function. That way exactly one of them claims the number.
      1. Written right after a label such as "کد ملی" -> national ID.
      2. Otherwise it must pass the national-ID checksum and must not look like an
         Iranian mobile number (starts with 9) -> national ID.
      3. Anything else stays a phone number, as before.
    """
    digits = norm_text[start:end]
    if len(digits) != 10 or not digits.isdigit():
        return False
    if NATIONAL_ID_LABEL.search(norm_text[max(0, start - 30):start]):
        return True
    return not digits.startswith("9") and iranian_national_id_check(digits)


def detect_emails(text, norm_text):
    results = []
    for match in re.finditer(r"\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b", norm_text):
        results.append({"type": "EMAIL", "start": match.start(), "end": match.end(), "text": text[match.start():match.end()], "confidence": "high"})
    return results


def detect_ips(text, norm_text):
    results = []
    for match in re.finditer(r"\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b", norm_text):
        parts = match.group().split(".")
        if all(0 <= int(part) <= 255 for part in parts):
            results.append({"type": "IP_ADDRESS", "start": match.start(), "end": match.end(), "text": text[match.start():match.end()], "confidence": "high"})
    return results


def detect_cards(text, norm_text):
    results = []
    for match in re.finditer(r"\b(?:\d[ -]*?){13,19}\b", norm_text):
        if luhn_check(match.group()):
            results.append({"type": "CREDIT_CARD", "start": match.start(), "end": match.end(), "text": text[match.start():match.end()], "confidence": "high"})
    return results


def detect_ibans(text, norm_text):
    results = []
    for match in re.finditer(r"\b[A-Z]{2}[0-9]{2}(?:[ -]?[A-Z0-9]){11,30}\b", norm_text, re.IGNORECASE):
        if iban_check(match.group()):
            results.append({"type": "IBAN", "start": match.start(), "end": match.end(), "text": text[match.start():match.end()], "confidence": "high"})
    return results


def detect_phones(text, norm_text):
    results = []
    
    for match in re.finditer(r"(?:\+98|0098|0)?9\d{9}\b", norm_text):
        
        if is_national_id_candidate(norm_text, match.start(), match.end()):
            continue
        results.append({"type": "PHONE", "start": match.start(), "end": match.end(), "text": text[match.start():match.end()], "confidence": "high"})

    
    for match in re.finditer(r"(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b", norm_text):
        
        if is_national_id_candidate(norm_text, match.start(), match.end()):
            continue
        
        if not any(max(match.start(), r["start"]) < min(match.end(), r["end"]) for r in results):
            results.append({"type": "PHONE", "start": match.start(), "end": match.end(), "text": text[match.start():match.end()], "confidence": "high"})
            
    return results


def detect_national_ids(text, norm_text):
    results = []
    
    for match in re.finditer(r"\b\d{3}-\d{2}-\d{4}\b", norm_text):
        results.append({"type": "NATIONAL_ID", "start": match.start(), "end": match.end(), "text": text[match.start():match.end()], "confidence": "high"})
        
    # 2. Iranian National ID (10 continuous digits)
    for match in re.finditer(r"\b\d{10}\b", norm_text):
        
        if not is_national_id_candidate(norm_text, match.start(), match.end()):
            continue
        if not any(max(match.start(), r["start"]) < min(match.end(), r["end"]) for r in results):
            results.append({"type": "NATIONAL_ID", "start": match.start(), "end": match.end(), "text": text[match.start():match.end()], "confidence": "high"})
            
    return results


def detect_structured_pii(text):
    norm_text = normalize_digits(text)
    all_findings = []
    all_findings.extend(detect_emails(text, norm_text))
    all_findings.extend(detect_ips(text, norm_text))
    all_findings.extend(detect_cards(text, norm_text))
    all_findings.extend(detect_ibans(text, norm_text))
    all_findings.extend(detect_phones(text, norm_text))
    all_findings.extend(detect_national_ids(text, norm_text))

    all_findings.sort(key=lambda x: x["start"])
    return all_findings