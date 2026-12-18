from pypdf import PdfReader
from pathlib import Path

pdf = Path(
    "backend/storage/uploads/ef47023fc4054c0b8f9931b2f5e2368b.pdf"
)

if not pdf.exists():
    raise FileNotFoundError(f"Medical PDF not found: {pdf}")

reader = PdfReader(str(pdf))

output = Path("docs/eval/medical_pdf_extracted.txt")
output.parent.mkdir(parents=True, exist_ok=True)

with output.open("w", encoding="utf-8") as f:
    for i, page in enumerate(reader.pages, 1):
        f.write(f"\n===== PAGE {i} =====\n")
        f.write(page.extract_text() or "")

print("PDF:", pdf.name)
print("Pages:", len(reader.pages))
print("Extraction completed!")