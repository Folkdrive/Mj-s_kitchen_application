import pdfkit

WKHTMLTOPDF_CMD = r"C:\Program Files\wkhtmltopdf\bin\wkhtmltopdf.exe"
config = pdfkit.configuration(wkhtmltopdf=WKHTMLTOPDF_CMD)

html = "<h1>Testing wkhtmltopdf</h1><p>Hello PDF</p>"
pdf = pdfkit.from_string(html, False, configuration=config)

print("Generated PDF bytes length:", len(pdf))
with open("test_invoice.pdf", "wb") as f:
    f.write(pdf)
print("Wrote test_invoice.pdf")