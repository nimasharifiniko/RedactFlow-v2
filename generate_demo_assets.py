import os
import pymupdf
from docx import Document
from PIL import Image, ImageDraw, ImageFont
import arabic_reshaper
from bidi.algorithm import get_display

# Create structured base folder
BASE_DIR = "demo_assets"

# Define subfolders for each feature
folders = {
    "doc": os.path.join(BASE_DIR, "1_Document_Redaction"),
    "vision": os.path.join(BASE_DIR, "2_Vision_OCR"),
    "meta": os.path.join(BASE_DIR, "3_Metadata_Scrubber"),
    "gateway": os.path.join(BASE_DIR, "4_AI_Gateway"),
    "scanner": os.path.join(BASE_DIR, "5_PII_Scanner", "target_folder")
}

for path in folders.values():
    os.makedirs(path, exist_ok=True)

def get_persian_text(text):
    reshaped_text = arabic_reshaper.reshape(text)
    return get_display(reshaped_text)

def create_text_file(filepath, content):
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)

def create_image(filepath, lines, is_persian=False):
    img = Image.new('RGB', (900, 500), color='white')
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/tahoma.ttf", 35)
    except IOError:
        font = ImageFont.load_default()

    y_offset = 50
    for line in lines:
        text = get_persian_text(line) if is_persian else line
        d.text((50, y_offset), text, fill='black', font=font)
        y_offset += 60
    img.save(filepath)

def create_dirty_pdf(filepath, author_name):
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((50, 50), "CONFIDENTIAL DOCUMENT\n\nThis file contains hidden metadata.")
    doc.set_metadata({"author": author_name, "creator": "GhostWriter Pro"})
    doc.save(filepath)
    doc.close()

def create_dirty_docx(filepath, author_name):
    doc = Document()
    doc.add_heading('Company Financial Report', 0)
    doc.add_paragraph('This is a highly confidential document.')
    doc.core_properties.author = author_name
    doc.core_properties.last_modified_by = "Admin"
    doc.save(filepath)

# ==========================================
# 1. Document Redaction Files
# ==========================================
en_contract = """EMPLOYMENT AGREEMENT\n\nEmployee Name: John Doe\nEmail: john.doe@techcorp.com\nPhone: +1 (555) 123-4567\nBank Account (IBAN): GB29 NWBK 6016 1331 9268 19\nNational ID: 123-45-6789"""

# Updated with mathematically VALID IBAN and National ID
fa_contract = """قرارداد محرمانه استخدام\n\nنام کارمند: علی رضایی\nآدرس ایمیل: ali.rezaei@techcorp.ir\nشماره تماس: ۰۹۱۲۳۴۵۶۷۸۹\nشماره شبا: IR820540102680020817909002\nکد ملی: 0012345679"""

create_text_file(os.path.join(folders["doc"], "EN_Employment_Contract.txt"), en_contract)
create_text_file(os.path.join(folders["doc"], "FA_قرارداد_استخدام.txt"), fa_contract)

# ==========================================
# 2. Vision OCR Files
# ==========================================
en_img_lines = ["CONFIDENTIAL INVOICE", "Client: Alice Smith", "Email: alice.smith@gmail.com", "Card: 4532 1234 5678 9010"]
create_image(os.path.join(folders["vision"], "EN_Scanned_Invoice.png"), en_img_lines, is_persian=False)

fa_img_lines = ["فاکتور محرمانه فروش", "خریدار: سارا محمدی", "ایمیل: sara.m@yahoo.com", "کارت: 6104 3377 1234 5678"]
create_image(os.path.join(folders["vision"], "FA_فاکتور_اسکن_شده.png"), fa_img_lines, is_persian=True)

# ==========================================
# 3. Metadata Scrubber Files
# ==========================================
create_dirty_pdf(os.path.join(folders["meta"], "EN_Dirty_Report.pdf"), "Hacker Man")
create_dirty_docx(os.path.join(folders["meta"], "FA_گزارش_کثیف.docx"), "علی کریمی")

# ==========================================
# 4. AI Gateway Prompt
# ==========================================
gateway_text = """Please write a formal warning email to john.doe@techcorp.com regarding his overdue payment for credit card 4111 1111 1111 1111. Do not mention my name."""
create_text_file(os.path.join(folders["gateway"], "Prompt_To_Copy.txt"), gateway_text)

# ==========================================
# 5. PII Scanner Target Folder
# ==========================================
create_text_file(os.path.join(folders["scanner"], "employee_1.txt"), "Name: Bob\nEmail: bob@company.com\nCard: 1111 2222 3333 4444")
create_text_file(os.path.join(folders["scanner"], "employee_2.txt"), "Name: Sarah\nEmail: sarah@company.com\nPhone: 09121234567")
create_text_file(os.path.join(folders["scanner"], "employee_3.txt"), "Name: Mike\nEmail: mike@company.com\nIP: 192.168.1.50")

print("✅ Demo assets generated successfully with valid Persian test data!")
print("📂 Look inside the 'demo_assets' folder. Everything is now organized by feature.")