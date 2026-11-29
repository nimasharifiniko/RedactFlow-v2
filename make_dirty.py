import pymupdf
from docx import Document

# ساخت یک PDF با اسم نویسنده جعلی
doc = pymupdf.open()
page = doc.new_page()
page.insert_text((50, 50), "This is a secret document.")
doc.set_metadata({"author": "Hacker Man", "creator": "Evil Tool"})
doc.save("sample_docs/dirty_test.pdf")
doc.close()

# ساخت یک Word با اسم نویسنده جعلی
word_doc = Document()
word_doc.add_paragraph("This is a secret document.")
word_doc.core_properties.author = "Hacker Man"
word_doc.save("sample_docs/dirty_test.docx")
print("Dirty files created in sample_docs/")
