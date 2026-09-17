import sys
from pathlib import Path
from fpdf import FPDF
import markdown

class PDF(FPDF):
    def __init__(self):
        super().__init__()
        # Cargar fuente Arial (Normal y Bold)
        self.add_font("Arial", "", "/System/Library/Fonts/Supplemental/Arial.ttf", uni=True)
        self.add_font("Arial", "B", "/System/Library/Fonts/Supplemental/Arial Bold.ttf", uni=True)
        self.add_font("Arial", "I", "/System/Library/Fonts/Supplemental/Arial Italic.ttf", uni=True)
        self.set_margins(20, 20, 20)

    def header(self):
        if self.page_no() == 1:
            return
        self.set_font("Arial", "I", 10)
        self.set_text_color(128, 128, 128)
        self.cell(0, 10, "Documentación - Analizador Semántico V3", border=False, align="R", new_x="LMARGIN", new_y="NEXT")
        self.line(20, 28, 190, 28)
        self.ln(5)

    def footer(self):
        self.set_y(-20)
        self.set_font("Arial", "I", 9)
        self.set_text_color(128, 128, 128)
        self.line(20, 277, 190, 277)
        self.cell(0, 10, f"Página {self.page_no()}", align="C")

def crear_pdf(ruta_salida):
    pdf = PDF()
    pdf.add_page()
    
    # Portada
    pdf.set_y(80)
    pdf.set_font("Arial", "B", 26)
    pdf.set_text_color(41, 128, 185) # Azul profesional
    pdf.cell(0, 15, "Documentación Técnica", align="C", new_x="LMARGIN", new_y="NEXT")
    
    pdf.set_font("Arial", "B", 20)
    pdf.set_text_color(44, 62, 80) # Gris oscuro
    pdf.cell(0, 15, "Analizador Semántico V3", align="C", new_x="LMARGIN", new_y="NEXT")
    
    pdf.ln(20)
    pdf.set_font("Arial", "", 12)
    pdf.set_text_color(100, 100, 100)
    pdf.cell(0, 10, "Arquitectura y Funcionamiento Interno", align="C", new_x="LMARGIN", new_y="NEXT")
    
    # Salto de página para el contenido
    pdf.add_page()
    
    # Contenido
    # Usaremos fpdf2 nativo para que quede perfecto
    def seccion(titulo):
        pdf.ln(5)
        pdf.set_font("Arial", "B", 16)
        pdf.set_text_color(41, 128, 185)
        pdf.cell(0, 10, titulo, new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(44, 62, 80)
        pdf.ln(2)

    def subseccion(titulo):
        pdf.ln(3)
        pdf.set_font("Arial", "B", 13)
        pdf.set_text_color(44, 62, 80)
        pdf.cell(0, 8, titulo, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(1)
        
    def parrafo(texto):
        pdf.set_font("Arial", "", 11)
        pdf.set_text_color(50, 50, 50)
        pdf.multi_cell(0, 6, texto)
        pdf.ln(3)
        
    def bullet(texto, negrita=""):
        pdf.set_font("Arial", "B" if negrita else "", 11)
        pdf.set_text_color(50, 50, 50)
        
        pdf.set_x(25)
        pdf.cell(5, 6, "•")
        
        if negrita:
            pdf.cell(pdf.get_string_width(negrita) + 2, 6, negrita)
            pdf.set_font("Arial", "", 11)
            pdf.multi_cell(0, 6, texto)
        else:
            pdf.multi_cell(0, 6, texto)
        pdf.ln(2)

    seccion("1. Introducción")
    parrafo("El Analizador Semántico (V3) es la fase del compilador responsable de verificar la consistencia de tipos y las reglas de significado del código fuente. Esta versión hereda la robustez de las validaciones de la versión anterior (V2) e introduce mejoras significativas en la precisión de la localización de errores, permitiendo identificar la línea y columna exacta donde ocurre un fallo.")

    seccion("2. Objetivos Principales")
    bullet(" Asegura que el valor asignado a una variable sea del tipo esperado.", "Control de Asignaciones:")
    bullet(" Verifica que las operaciones se realicen entre tipos compatibles (ej. no sumar un booleano con un entero).", "Inferencia y Chequeo de Tipos:")
    bullet(" Ofrece retroalimentación detallada al programador para facilitar la depuración.", "Reporte de Errores Preciso:")

    seccion("3. Arquitectura del Código")
    parrafo("El código se estructura utilizando programación orientada a objetos, extendiendo la clase base AnalizadorSemanticoV2 para reutilizar la lógica de evaluación y especializar el manejo de errores. Los métodos clave son:")
    
    subseccion("Método: variable()")
    parrafo("Administra la recolección de variables dentro del entorno de ejecución, asegurándose de registrar su ubicación exacta para reportes futuros de errores o advertencias.")
    
    subseccion("Método: comparar_asignacion()")
    parrafo("Valida que la expresión a la derecha de una asignación concuerde con el tipo definido por la variable a la izquierda. Utiliza las nuevas capacidades de ubicación para reportar exactamente dónde falla la asignación.")
    
    subseccion("Método: _evaluar()")
    parrafo("Es el motor del análisis semántico. Recorre el Árbol de Sintaxis Abstracta (AST) evaluando recursivamente las expresiones. Valida operaciones aritméticas y relacionales, y deduce el tipo resultante (entero o booleano), detectando incompatibilidades.")

    seccion("4. Flujo de Ejecución (Pipeline)")
    parrafo("El método compilar(codigo) orquesta el proceso completo de compilación en tres fases estrictamente secuenciales. Si alguna fase falla, el proceso se interrumpe y se reportan los errores correspondientes:")
    bullet(" AnalizadorLexicoV2 convierte el texto de entrada en una secuencia de tokens.", "1. Fase Léxica:")
    bullet(" AnalizadorSintacticoV2 agrupa los tokens en una estructura jerárquica (AST).", "2. Fase Sintáctica:")
    bullet(" Se validan las reglas de significado (tipos, variables, operaciones) sobre el AST.", "3. Fase Semántica:")

    seccion("5. Salidas y Reportes")
    parrafo("La función guardar_resultado() se encarga de generar los artefactos de compilación en formato JSON, lo cual es de gran utilidad para auditar o depurar el comportamiento interno del compilador. Genera los siguientes archivos:")
    bullet(" progfte.tok.v2.json (Tokens)")
    bullet(" progfte.tab.v2.json (Tabla Léxica)")
    bullet(" progfte.ast.v2.json (Árbol Sintáctico)")
    bullet(" progfte.sem.v3.json (Resultados del Semántico)")
    parrafo("Adicionalmente, genera una representación visual (arte ASCII) del árbol semántico anotado si la compilación es exitosa, o una lista detallada de errores en caso contrario.")
    
    pdf.output(ruta_salida)
    print(f"PDF generado exitosamente en: {ruta_salida}")

if __name__ == "__main__":
    ruta = "/Users/cesaron/Documents/GitHub/compiler/Documentacion_Analizador_Semantico.pdf"
    crear_pdf(ruta)
