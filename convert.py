from fpdf import FPDF
import markdown
import re

# Leemos el markdown
md_path = '/Users/cesaron/.gemini/antigravity-ide/brain/34b08dff-9d8d-4d67-b97c-8e766316bded/qa_report.md'
with open(md_path, 'r', encoding='utf-8') as f:
    md_text = f.read()

# Remover emojis y caracteres especiales no soportados por helvetica
md_text = re.sub(r'[^\x00-\x7FáéíóúÁÉÍÓÚñÑüÜ¡¿]', '', md_text)
# We need to make sure we don't remove markdown chars, so removing just non-ascii but keeping some accents.
# A better way is encoding to ascii ignore and back.
md_text = md_text.encode('ascii', 'ignore').decode('ascii')

# Convertimos a HTML
html_content = markdown.markdown(md_text, extensions=['extra'])

# Creamos el PDF
class PDF(FPDF):
    def header(self):
        self.set_font("helvetica", "B", 15)
        self.cell(0, 10, "QA Report - Analizador Semantico", border=False, align="C", new_x="LMARGIN", new_y="NEXT")
        self.ln(10)

    def footer(self):
        self.set_y(-15)
        self.set_font("helvetica", "I", 8)
        self.cell(0, 10, f"Pagina {self.page_no()}", align="C")

pdf = PDF()
pdf.add_page()
pdf.set_font("helvetica", size=12)

# Escribimos el HTML en el PDF
pdf.write_html(html_content)

# Guardamos
output_path = '/Users/cesaron/Documents/GitHub/compiler/QA_Report_Formatted.pdf'
pdf.output(output_path)
print("PDF generado con exito en:", output_path)
