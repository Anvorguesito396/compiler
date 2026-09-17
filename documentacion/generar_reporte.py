"""Genera el reporte académico y su fuente Markdown a partir de la versión actual.

Ejecutar con Python que tenga reportlab y pypdf instalados. No modifica analizadores.
"""
from pathlib import Path
import hashlib
import json
import sys
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Preformatted,
)
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from Semantico.SemV3.AnalizadorSemanticoV3 import compilar, arbol_texto

OUT = ROOT / 'output' / 'pdf'
OUT.mkdir(parents=True, exist_ok=True)
HERE = Path(__file__).resolve().parent
FECHA = '16 de septiembre de 2026'
PDF = OUT / 'Reporte_Analizador_Semantico.pdf'

pdfmetrics.registerFont(TTFont('Texto', 'C:/Windows/Fonts/arial.ttf'))
pdfmetrics.registerFont(TTFont('TextoBold', 'C:/Windows/Fonts/arialbd.ttf'))
pdfmetrics.registerFont(TTFont('Codigo', 'C:/Windows/Fonts/consola.ttf'))
pdfmetrics.registerFontFamily('Texto', normal='Texto', bold='TextoBold', italic='Texto', boldItalic='TextoBold')
AZUL = colors.HexColor('#17364d')
VERDE = colors.HexColor('#21736d')
GRIS = colors.HexColor('#51616c')
CLARO = colors.HexColor('#edf3f6')
BORDE = colors.HexColor('#d8e1e6')
W, H = 612, 792
ANCHO = 508
estilos = {
    'titulo': ParagraphStyle('titulo', fontName='TextoBold', fontSize=21, leading=26, textColor=AZUL, spaceAfter=13),
    'sub': ParagraphStyle('sub', fontName='TextoBold', fontSize=11.5, leading=15, textColor=VERDE, spaceBefore=10, spaceAfter=6),
    'p': ParagraphStyle('p', fontName='Texto', fontSize=10.2, leading=14.4, textColor=colors.HexColor('#23343d'), spaceAfter=8),
    'nota': ParagraphStyle('nota', fontName='Texto', fontSize=8.5, leading=11.7, textColor=GRIS, spaceAfter=7),
    'celda': ParagraphStyle('celda', fontName='Texto', fontSize=9, leading=12, textColor=AZUL),
    'cabecera': ParagraphStyle('cabecera', fontName='TextoBold', fontSize=9, leading=12, textColor=colors.white),
    'codigo': ParagraphStyle('codigo', fontName='Codigo', fontSize=8.2, leading=10.2, textColor=AZUL,
                            backColor=CLARO, borderPadding=9, spaceBefore=4, spaceAfter=10),
    'cover': ParagraphStyle('cover', fontName='TextoBold', fontSize=28, leading=33, textColor=AZUL, spaceAfter=18),
}

story, md, titulos = [], [], []

def texto(s):
    # El documento usa referencias numéricas; el texto del repositorio no es HTML.
    return escape(str(s)).replace('\n', '<br/>')

def pagina(titulo):
    if titulos:
        story.append(PageBreak())
    titulos.append(titulo)
    md.extend(['', f'# {titulo}', ''])
    if len(titulos) != 1:
        story.append(Paragraph(texto(titulo), estilos['titulo']))

def p(s, nota=False):
    story.append(Paragraph(texto(s), estilos['nota' if nota else 'p']))
    md.extend([s, ''])

def sub(s):
    story.append(Paragraph(texto(s), estilos['sub']))
    md.extend([f'## {s}', ''])

def codigo(s, tam=8.2):
    estilo = ParagraphStyle('fragmento', parent=estilos['codigo'], fontSize=tam, leading=tam + 2)
    for l in s.splitlines():
        if pdfmetrics.stringWidth(l, 'Codigo', tam) > ANCHO - 20:
            raise ValueError(f'Línea de código demasiado ancha: {l}')
    story.append(Preformatted(s, estilo))
    md.extend(['```text', s, '```', ''])

def tabla(cabeceras, filas, anchos=None):
    datos = [[Paragraph(texto(c), estilos['cabecera']) for c in cabeceras]]
    datos += [[Paragraph(texto(c), estilos['celda']) for c in fila] for fila in filas]
    t = Table(datos, colWidths=anchos or [ANCHO / len(cabeceras)] * len(cabeceras), repeatRows=1, hAlign='LEFT')
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0),(-1,0), AZUL), ('VALIGN',(0,0),(-1,-1),'TOP'),
        ('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white, CLARO]),
        ('LINEBELOW',(0,0),(-1,0),0.8,AZUL), ('LINEBELOW',(0,1),(-1,-1),0.35,BORDE),
        ('LEFTPADDING',(0,0),(-1,-1),8), ('RIGHTPADDING',(0,0),(-1,-1),8),
        ('TOPPADDING',(0,0),(-1,-1),7), ('BOTTOMPADDING',(0,0),(-1,-1),7),
    ]))
    story.extend([t, Spacer(1,9)])
    md.append('| ' + ' | '.join(cabeceras) + ' |')
    md.append('| ' + ' | '.join('---' for _ in cabeceras) + ' |')
    for fila in filas:
        md.append('| ' + ' | '.join(str(c).replace('\n','; ').replace('|','/') for c in fila) + ' |')
    md.append('')

def pie(canvas, doc):
    num = doc.page
    if num > 1:
        canvas.setStrokeColor(BORDE)
        canvas.line(52, H-38, W-52, H-38)
        canvas.setFont('Texto', 8)
        canvas.setFillColor(GRIS)
        canvas.drawString(52,H-29,'REPORTE DE PRÁCTICA  |  ANÁLISIS SEMÁNTICO')
    canvas.setStrokeColor(BORDE)
    canvas.line(52,40,W-52,40)
    canvas.setFont('Texto',8)
    canvas.setFillColor(GRIS)
    canvas.drawString(52,27,'Léxico V2 · Sintáctico V2 · Semántico V3')
    canvas.drawRightString(W-52,27,str(num))


# Evidencia local: pruebas realizadas nuevamente antes de redactar el reporte.
resultados = {}
for version in (2,3):
    path = ROOT / f'Semantico/SemV{version}/output/resultados_semantico_v{version}.json'
    resultados[version] = json.loads(path.read_text(encoding='utf-8'))
assert resultados[3]['aprobadas'] == resultados[3]['total'] == 142
assert resultados[2]['aprobadas'] == resultados[2]['total'] == 93
fuentes = {}
for nombre in ('progfte1.txt','progfte2.txt','progfte2_sintactico.txt','progfte2_lexico.txt'):
    r = compilar((ROOT/nombre).read_text(encoding='utf-8-sig'))
    fuentes[nombre] = dict(exito=r['exito'], fase=r['fase'], errores=r['errores'])
assert fuentes['progfte1.txt']['exito']
assert [len(fuentes[n]['errores']) for n in ('progfte2.txt','progfte2_sintactico.txt','progfte2_lexico.txt')] == [30,8,6]

pagina('Portada')
story.append(Spacer(1,22))
p('INSTITUTO TECNOLÓGICO DE CD. GUZMÁN', nota=True)
p('Departamento de Sistemas y Computación', nota=True)
story.append(Spacer(1,42))
story.append(Paragraph('Analizador<br/>semántico', estilos['cover']))
p('Reporte de práctica · Implementación y verificación')
p('Integración del léxico V2, sintáctico V2 y semántico V3')
story.append(Spacer(1,25))
tabla(['Dato de identificación','Información'],[
    ['Número de práctica','[Completar por el equipo]'],
    ['Materia','[Completar por el equipo]'],
    ['Grupo','[Completar por el equipo]'],
    ['Integrantes y matrículas','[Completar nombres y matrículas]'],
    ['Docente','Marco Antonio Guzmán S. (según rúbrica)'],
    ['Fecha de elaboración',FECHA],
], [150,358])
story.append(Spacer(1,20))
p('Versión técnica para revisión. Completar los datos de portada y las conclusiones personales antes de la entrega.', nota=True)
p('La identificación institucional y del docente se toma de la rúbrica proporcionada [2].', nota=True)

pagina('Índice')
tabla(['Sección','Página'],[
    ['Portada','1'],['Índice','2'],['1. Introducción y objetivos','3'],
    ['1.1 Antecedentes','4'],
    ['2. Formato del lenguaje','5'],['3. Gramática implementada','6'],
    ['4. Desarrollo y arquitectura','7'],['5. Esquemas de traducción: léxico y sintaxis','8'],
    ['6. Acciones semánticas de las sentencias','9'],['7. Expresiones y pila semántica','10'],
    ['8. Árbol anotado de una expresión','11'],['9. Condicionales y árbol anotado','12'],
    ['10. Implementación y ejecución','13'],['11. Pruebas y resultados','14'],
    ['12. Diagnósticos y limitaciones','15'],['13. Conclusiones','16'],
    ['14. Referencias y preparación de entrega','17'],
], [450,58])
p('Las referencias [1] a [6] se identifican en la última sección. Los ejemplos de código pertenecen al lenguaje del proyecto; los algoritmos con asignaciones de atributos son pseudocódigo explicativo.', nota=True)

pagina('1. Introducción y objetivos')
p('El análisis semántico representa la siguiente etapa del proyecto de compilador desarrollado en las prácticas anteriores. Su principal función consiste en verificar que las instrucciones, además de respetar la gramática del lenguaje, utilicen correctamente las variables y los tipos de datos. Para ello se toma el árbol construido durante el análisis sintáctico y se incorporan atributos que describen el tipo de cada expresión.')
codigo('ent x;\ncad yu = "Hola mundo";\n...\nx = 7 + 8 / 8;   /* Tipos compatibles. */\nx = yu + 8;      /* cad + ent: error semantico. */')
p('En este proyecto se implementó un analizador semántico en Python que recorre el árbol de sintaxis abstracta (AST), consulta una tabla de símbolos y utiliza una pila para procesar tipos [1]. El módulo se enfoca en declaraciones, asignaciones, operaciones aritméticas, comparaciones y sentencias básicas. En el ejemplo anterior, ambas asignaciones tienen una estructura válida; sin embargo, yu + 8 se rechaza porque combina una cadena con un entero.')
sub('Objetivo general')
p('Implementar y verificar un analizador semántico integrado que compruebe declaraciones, compatibilidad de tipos y sentencias condicionales, y produzca diagnósticos con ubicación y un árbol anotado.')
sub('Objetivos específicos')
p('1. Conservar la gramática y los nombres de nodos del proyecto.\n2. Registrar variables en una tabla de símbolos global.\n3. Aplicar reglas de tipos a expresiones, inicializaciones y asignaciones.\n4. Recorrer ambas ramas de los condicionales y sus anidamientos.\n5. Usar una pila semántica y conservar línea y columna.\n6. Verificar resultados con programas válidos, negativos y pruebas automáticas.')
sub('Alcance de la práctica documentada')
p('Se incluyen los tipos ent, cad y bool; declaraciones, lectura, impresión general, aritmética y si/sino. Por el alcance acordado del proyecto no se implementan ciclos, funciones ni las variantes printInt/printBool. La rúbrica [2] las menciona; su exclusión debe ser aceptada por el docente. La documentación sintáctica previa [6] aporta los antecedentes; no sustituye el enunciado completo de la práctica 1.')

pagina('1.1 Antecedentes')
p('El desarrollo del analizador semántico se apoya directamente en los resultados obtenidos durante las fases léxica y sintáctica. En la documentación de la práctica anterior [6] se describe un analizador descendente predictivo LL(1), encargado de reconocer declaraciones, expresiones aritméticas, condicionales y operaciones de entrada y salida. Su resultado principal es un árbol que organiza jerárquicamente los elementos del programa.')
sub('Integración de las etapas anteriores')
p('En aquella versión, el analizador léxico generaba los archivos .tok y .tab. El sintáctico recuperaba los lexemas mediante un mapa de códigos y el diccionario LEXEMA_A_TIPO, y almacenaba el árbol en un archivo .sin. Este proceso permitía relacionar los identificadores y literales con las reglas de la gramática [6].')
p('La integración actual conserva el lenguaje y la estructura de sus nodos, pero transmite los datos directamente en memoria: el léxico V2 entrega tokens con tipo, lexema, línea y columna; el sintáctico V2 construye el AST; y el semántico V3 recibe ese árbol para verificar sus tipos [1]. Los archivos de salida quedan como evidencia de la ejecución.')
sub('De la estructura a la compatibilidad de tipos')
p('Las reglas E, T y F del sintáctico establecen la precedencia de suma, resta, multiplicación y división. Como F admite números, identificadores, cadenas y booleanos, reconocer una expresión no garantiza que sus operandos sean compatibles. Esta diferencia da origen a la comprobación semántica: se conserva la estructura reconocida y se verifica qué operaciones permite cada tipo.')
p('Por ejemplo, x = yu + 8; respeta el orden identificador, asignación, expresión y punto y coma. Si yu fue declarada como cad, la suma debe generar un diagnóstico. De manera similar, una variable puede aparecer en una posición gramatical correcta sin haber sido declarada. Aunque la documentación anterior menciona esta última revisión dentro del parser, en la cadena actual corresponde al analizador semántico.')
sub('Continuidad del proyecto')
p('Se mantienen las declaraciones globales, los bloques si/sino y la representación del árbol mediante ramas. A esta base se agregan la tabla semántica de nombres y tipos, las reglas de compatibilidad, la pila de tipos y los atributos del árbol anotado. La tabla léxica de lexemas y la tabla semántica cumplen funciones diferentes: la primera describe el texto reconocido y la segunda permite validar el uso de las variables.')

pagina('2. Formato del lenguaje')
tabla(['Elemento','Formato y significado'],[
    ['Programa','programa ID, declarar, declaraciones, inicio, sentencias, fin.'],
    ['Tipos','ent: entero; cad: cadena; bool: verdadero o falso.'],
    ['Identificadores','[a-zA-Z][a-zA-Z0-9]*. Inician con letra ASCII; distinguen mayúsculas de minúsculas.'],
    ['Números','[0-9]+. La gramática no incluye signo unario ni números decimales.'],
    ['Cadenas','Texto entre comillas dobles, en una sola línea. No hay secuencias de escape.'],
    ['Comentarios','/* ... */; pueden ocupar varias líneas y no se anidan.'],
    ['Separadores','Punto y coma al terminar declaraciones, asignaciones, leer e imprimir; coma para declarar varias variables.'],
    ['Operadores','Aritméticos: +, -, *, /. Relacionales: ==, >, <. Asignación: =.'],
], [108,400])
sub('Palabras reservadas')
codigo('programa  declarar  inicio  fin\nent  cad  bool\nleer  imprimir\nsi  entonces  sino\nverdadero  falso')
sub('Declaraciones e instrucciones')
codigo('ent x, precio = 20;\ncad mensaje = "Hola mundo";\nbool activo = verdadero;\nleer(x);\nx = (x + precio) * 2;\nimprimir(mensaje);')
p('Los inicializadores solo admiten un literal o identificador. Las expresiones entre paréntesis se permiten en el cuerpo. En un si se requiere una comparación explícita entre dos expresiones. Por ejemplo, si (activo == verdadero) es admitido, mientras que si (activo) no pertenece a la gramática actual.', nota=True)
p('El léxico normaliza CRLF/CR y reconoce BOM UTF-8. Las posiciones son base 1; una tabulación cuenta como un carácter. Los patrones regulares se aplican con re [3], mientras que cadenas y comentarios se recorren con reglas específicas.', nota=True)

pagina('3. Gramática implementada')
p('La siguiente notación EBNF describe las producciones efectivas del sintáctico V2 [1]. Las comillas distinguen terminales; {A} significa cero o más repeticiones y [A] indica una parte opcional. EOF es el fin de la entrada.')
codigo('programa = "programa" ID "declarar" {declaracion}\n           "inicio" {sentencia} "fin" EOF ;\n\ndeclaracion = TIPO variable {"," variable} ";" ;\nvariable = ID ["=" valor] ;\nvalor = NUMERO | CADENA | BOOL | ID ;\nTIPO = "ent" | "cad" | "bool" ;\nBOOL = "verdadero" | "falso" ;\n\nsentencia = asignacion | lectura | impresion | condicional ;\nasignacion = ID "=" expresion ";" ;\nlectura = "leer" "(" ID ")" ";" ;\nimpresion = "imprimir" "(" expresion ")" ";" ;\n\ncondicional = "si" "(" condicion ")" "entonces"\n              {sentencia} ["sino" {sentencia}] "fin" ;\ncondicion = expresion opRel expresion ;\nopRel = "==" | ">" | "<" ;\n\nexpresion = termino {("+" | "-") termino} ;\ntermino = factor {("*" | "/") factor} ;\nfactor = NUMERO | CADENA | BOOL | ID\n         | "(" expresion ")" ;', 8.6)
sub('Precedencia y asociación')
p('La separación entre expresión, término y factor hace que multiplicación y división se agrupen antes que suma y resta. Los operadores del mismo nivel se reducen de izquierda a derecha. Los paréntesis crean una expresión interna y cambian la agrupación.')
codigo('7 + 8 / 8       se agrupa como 7 + (8 / 8)\n(7 + 8) / 3     conserva primero la suma interna\n8 - 3 - 1       se reduce como (8 - 3) - 1')
p('Los bloques terminan con fin, sin punto y coma. El programa exige el fin exterior y el fin de cada condicional. No se admiten declaraciones dentro de las ramas ni una comparación como expresión de asignación. Estas restricciones preservan la gramática del proyecto, no son errores pendientes de corregir.', nota=True)

pagina('4. Desarrollo y arquitectura')
p('El módulo de análisis semántico se desarrolló como continuación del analizador sintáctico. Su propósito es recorrer una estructura ya reconocida por la gramática y comprobar las relaciones entre sus tipos. La implementación se organizó por versiones para conservar los analizadores iniciales y distinguir las responsabilidades de cada fase. El flujo general se presenta a continuación:')
tabla(['Fase','Entrada','Resultado válido'],[
    ['Léxico V2','Texto original','Lista Token(tipo, lexema, linea, columna).'],
    ['Sintáctico V2','Tokens completos','AST con declaraciones, sentencias y ubicaciones.'],
    ['Semántico V3','AST válido','Tabla semántica, tipos inferidos, diagnósticos y pila.'],
    ['Presentación','Resultado de la cadena','JSON estructurado y árbol o errores en texto.'],
], [95,125,288])
codigo('FUENTE\n  │\n  ├── Léxico V2 ── error léxico → detener\n  │       │ tokens válidos\n  │       ▼\n  ├── Sintáctico V2 ── error sintáctico → detener\n  │       │ AST válido\n  │       ▼\n  └── Semántico V3 → errores o árbol anotado')
sub('Responsabilidad de cada estructura')
p('La tabla léxica reúne lexemas y sus ocurrencias; es informativa. La tabla semántica relaciona nombres de variables con tipos declarados. El AST representa relaciones jerárquicas; la pila semántica almacena temporalmente tipos al reducir operadores. Son estructuras con propósitos distintos.')
sub('Relación entre V2 y V3 del semántico')
p('V3 hereda la clase del semántico V2: conserva la tabla global, las validaciones de sentencias y la pila. Especializa la ubicación de cada variable, inicializador y operador. Por eso debe distribuirse también Semantico/SemV2/AnalizadorSemanticoV2.py junto con V3.')
p('El programa no interpreta leer ni imprimir: los valida. Tampoco selecciona una rama por el valor de la condición; recorre ambas para detectar errores de tipos. No genera código máquina ni código intermedio.', nota=True)

pagina('5. Esquemas de traducción: léxico y sintaxis')
p('En este proyecto, “traducción” significa transformar el fuente en tokens, luego en AST y finalmente en atributos de tipos. Los esquemas siguientes expresan las acciones de la implementación; no representan un generador de código ejecutable.')
sub('Esquema léxico')
codigo('si se reconoce un lexema válido:\n    token = (categoría, lexema, línea, columna)\n    agregar token a la secuencia\nsi es espacio o comentario:\n    avanzar conservando línea y columna; no emitir token\nsi no pertenece al lenguaje:\n    registrar diagnóstico léxico; avanzar\nal terminar: emitir EOF')
p('Los identificadores se reclasifican consultando las palabras reservadas. Se reconoce == antes que =. Dentro de una cadena, los caracteres /* no abren comentarios. Un número unido a letras, como 12abc, se reporta como inválido en lugar de dividirlo en tokens aceptables [1,3].')
sub('Esquema de construcción del AST')
tabla(['Producción o regla','Acción de traducción'],[
    ['programa','Crear nodo programa con nombre, declaraciones y sentencias.'],
    ['declaración / variable','Agregar nombre, tipo_dato y valor; conservar ubicación del ID y del inicializador.'],
    ['asignación','Crear asignacion(variable, expresion) en la posición del destino.'],
    ['leer / imprimir','Crear leer(variable) o imprimir(expresion).'],
    ['si / condición','Crear si(condicion, entonces, sino). condición contiene [izquierda, operador, derecha].'],
    ['expresión / término','Crear hijos alternados: [operando, operador, operando, ...]. Guardar posiciones de operadores.'],
    ['factor','Envolver un número, cadena, booleano, ID o expresión entre paréntesis.'],
], [130,378])
p('Las reglas de sintaxis no consultan si un ID está declarado. Ante errores se recuperan sentencias cuando es posible, pero parsear() devuelve None si existe cualquier diagnóstico sintáctico. No se entrega ese árbol parcial al semántico.', nota=True)

pagina('6. Acciones semánticas de las sentencias')
p('Sea Γ la tabla global de símbolos: Γ(nombre) devuelve el tipo declarado. El atributo tipo_inferido se agrega a los nodos analizados. El marcador error permite continuar el recorrido sin inventar un tipo válido.')
tabla(['Construcción','Acción semántica'],[
    ['Declaración','Si el nombre existe, reportar duplicidad y conservar la primera entrada. Si no existe, registrar Γ(nombre) = tipo_dato.'],
    ['Inicialización','Obtener tipo del lexema literal o de Γ(ID); compararlo con tipo_dato. Guardar tipo_inicializador.'],
    ['Asignación','Buscar tipo del destino, evaluar la expresión y exigir igualdad de tipos. Anotar el tipo declarado del destino.'],
    ['leer(ID)','Comprobar que ID exista y anotar su tipo. Se aceptan los tres tipos.'],
    ['imprimir(E)','Evaluar E. Se aceptan ent, cad o bool si la expresión es válida.'],
    ['si(C) / sino','Evaluar C y exigir bool; recorrer entonces y sino, incluidos anidamientos.'],
], [110,398])
sub('Orden del análisis')
codigo('limpiar tabla, errores y pila\npara cada declaración: registrar nombre y tipo\npara cada declaración con valor: validar inicializador\npara cada sentencia: aplicar su regla semántica')
p('Registrar todas las declaraciones antes de revisar los valores conserva el ámbito global del proyecto. En consecuencia, una inicialización puede referirse a un nombre declarado después. No se comprueba si una variable ya recibió un valor en tiempo de ejecución ni se prohíbe una autorreferencia solo por su orden.')
sub('Compatibilidad de asignación')
codigo('tipoDestino = Γ(ID)\ntipoExpresion = evaluar(E)\nsi ninguno es error y tipoDestino != tipoExpresion:\n    registrar incompatibilidad de tipos')
p('Una asignación rechazada puede conservar tipo_inferido del destino, por ejemplo ent. Esa anotación describe la variable; no significa que toda la sentencia sea válida. La aprobación global depende del campo exito y de la lista de errores.', nota=True)

pagina('7. Expresiones y pila semántica')
tabla(['Expresión','Condición de validez','Tipo resultante'],[
    ['NUMERO / CADENA / BOOL','Literal clasificado por el sintáctico','ent / cad / bool'],
    ['ID','ID pertenece a Γ','Γ(ID)'],
    ['factor(E)','Heredar atributo del hijo','tipo(E)'],
    ['E + E, E - E, E * E, E / E','Ambos operandos ent','ent'],
    ['E > E, E < E','Ambos operandos ent','bool'],
    ['E == E','Ambos operandos del mismo tipo','bool'],
    ['Operando con error','Propagar diagnóstico ya detectado','error'],
], [159,229,120])
sub('Esquema de traducción de expresiones')
codigo('F → NUMERO { F.tipo = ent; anotar(F); apilar(ent); }\nF → CADENA { F.tipo = cad; anotar(F); apilar(cad); }\nF → BOOL   { F.tipo = bool; anotar(F); apilar(bool); }\nF → ID     { F.tipo = buscar(Γ, ID); apilar(F.tipo); }\nE → E1 op E2\n    visitar(E1); visitar(E2);\n    derecha = desapilar(); izquierda = desapilar();\n    E.tipo = comprobar(op, izquierda, derecha);\n    anotar(E); apilar(E.tipo);')
p('La pila sigue el orden último en entrar, primero en salir. El operando derecho se extrae antes que el izquierdo. La implementación usa append y pop sobre una lista de Python, patrón descrito en la documentación de estructuras de datos [5].')
sub('Secuencia ilustrativa para 7 + 8 / 8')
tabla(['Acción relevante','Pila de tipos (base a la izquierda)'],[
    ['Leer 7, 8 y 8','[ent, ent, ent]'],
    ['Reducir 8 / 8','[ent, ent]'],
    ['Reducir la suma','[ent]'],
    ['Devolver tipo de la expresión','[]'],
], [245,263])
p('La tabla muestra las reducciones esenciales; la traza real también registra apilados y desapilados de nodos envolventes. La división se clasifica como ent según la regla del proyecto; no se calcula un cociente ni se detecta división por cero.', nota=True)

pagina('8. Árbol anotado de una expresión')
p('Ejemplo: ent x; y la sentencia x = 7 + 8 / 8;. El árbol siguiente se obtuvo con arbol_texto() de V3 sobre el nodo de asignación. Se conserva la jerarquía real del parser y sus atributos [1].')
ejemplo = compilar('programa p declarar ent x; inicio x = 7 + 8 / 8; fin')
arbol = arbol_texto(ejemplo['ast']['sentencias'][0])
codigo(arbol, 8.1)
p('La división pertenece al segundo término. Sus dos números son ent, por lo que el término es ent. La expresión suma dos términos enteros y también resulta ent. Finalmente, el destino x es ent y la asignación es compatible.')
p('tipo_inferido es una anotación de tipo, no el valor numérico de la expresión. La representación con ramas facilita inspeccionar la precedencia y conserva todos los niveles de expresión, término y factor.', nota=True)

pagina('9. Condicionales y árbol anotado')
p('Un condicional contiene una expresión de comparación y dos listas de sentencias. El siguiente programa breve usa las tres categorías de datos y una rama sino:')
codigo('programa ejemplo\ndeclarar\n    ent x = 7;\n    cad texto = "Hola mundo";\n    bool activo = verdadero;\ninicio\n    si (x > 0) entonces\n        imprimir(texto);\n    sino\n        activo = falso;\n    fin\nfin', 8.5)
codigo('si\n├── condicion: > [bool]\n│   ├── x [ent]\n│   └── 0 [ent]\n├── entonces:\n│   └── imprimir [cad]\n│       └── texto [cad]\n└── sino:\n    └── asignacion activo [bool]\n        └── falso [bool]', 9)
p('Figura explicativa simplificada: omite los envoltorios expresión/término/factor para concentrarse en las ramas. La salida real incluye esos nodos, como se mostró en la sección anterior.', nota=True)
sub('Acciones durante el recorrido')
p('Primero se obtiene el tipo de x y de 0; la comparación > entre enteros da bool. Después se verifica imprimir(texto) y la asignación activo = falso. El recorrido examina ambas ramas sin calcular si x > 0 es verdadero. Si una rama contiene otro si, se aplica recursivamente el mismo procedimiento.')
p('El parser exige un operador relacional en la condición. Por eso si (7) o si (activo) se rechazan en sintaxis antes de la comprobación booleana. El chequeo semántico de bool sigue disponible para el AST, pero los ejemplos del lenguaje fuente deben respetar su gramática.', nota=True)

pagina('10. Implementación y ejecución')
tabla(['Archivo / clase','Responsabilidad'],[
    ['Lexico/AnalizadorLexicoV2.py','analizar_lexico y tabla_lexica: reconocimiento y ocurrencias.'],
    ['Sintactico/AnalizadorSintacticoV2.py','AnalizadorSintactico: consumir, r_programa, r_sentencia, r_condicion y expresiones.'],
    ['Semantico/SemV2/AnalizadorSemanticoV2.py','Clase base: tabla, inicialización, sentencias, diagnósticos y pila.'],
    ['Semantico/SemV3/AnalizadorSemanticoV3.py','Ubicaciones precisas, compilar, formatear_diagnostico, arbol_texto y salidas.'],
], [233,275])
p('Se utiliza Python y su biblioteca estándar. Desde la raíz del repositorio se puede ejecutar el siguiente comando; para evitar confusiones con el archivo predeterminado se indica siempre --fuente:')
codigo('python -B Semantico/SemV3/AnalizadorSemanticoV3.py --fuente progfte1.txt', 8.2)
p('El archivo predeterminado de la revisión consultada es progfte2.txt; --fuente permite elegir otro.', nota=True)
tabla(['Salida en Semantico/SemV3/output','Contenido'],[
    ['progfte.sem.v3.json','Resultado completo: exito, fase, errores, tokens, tablas, AST y traza.'],
    ['progfte.sem.v3','Árbol legible si hay éxito; diagnósticos si hay errores.'],
    ['progfte.ast.v2.json','AST anotado si la sintaxis fue válida; null si falló antes.'],
    ['progfte.tok.v2.json','Tokens con sus ubicaciones.'],
    ['progfte.tab.v2.json','Tabla informativa de lexemas y ocurrencias.'],
], [224,284])
p('Las salidas se reemplazan en cada ejecución; no se usan como entrada de otra fase. JSON permite conservar diccionarios y listas para inspección posterior [4]. El código de salida es 0 si hay éxito, 1 por errores del fuente o de entrada y 2 por argumentos CLI incorrectos.')
p('Si hay errores semánticos, el JSON aún conserva el AST analizado para diagnóstico; el archivo de texto muestra los errores. El mensaje “No se genera árbol semántico anotado” se refiere a la presentación de éxito, no a la ausencia absoluta del AST en JSON.', nota=True)

pagina('11. Pruebas y resultados')
p(f'Las suites se ejecutaron nuevamente el {FECHA}. Los resultados se leen de los archivos generados por las pruebas [1]. Un caso negativo aprueba cuando se rechaza con el diagnóstico o la fase esperados; PASS no significa que ese programa fuente sea válido.')
tabla(['Suite','Resultado','Interpretación'],[
    ['Semántico V2','93 / 93','Compatibilidad con fases originales y reglas sobre AST.'],
    ['Cadena V2 / V2 / V3','142 / 142','Fuente, tipos, ubicaciones, compatibilidad y comandos CLI.'],
], [152,78,278])
tabla(['Grupo de la suite V3','Casos'],[
    ['Programas válidos y negativos; restricciones gramaticales','40'],
    ['Mensajes de V1 y formato visible','7'],
    ['Siete operadores × tres tipos izquierdos × tres derechos','63'],
    ['Ubicaciones, recuperación, pila y árbol','15'],
    ['Compatibilidad de AST con el sintáctico original','4'],
    ['Interfaces CLI y fallos de entrada','12'],
    ['Integridad de versiones anteriores durante las pruebas','1'],
], [450,58])
tabla(['Fuente adicional','Resultado observado'],[
    ['progfte1.txt','Válido: 0 errores en la cadena completa.'],
    ['progfte2.txt','30 errores semánticos.'],
    ['progfte2_sintactico.txt','8 errores sintácticos; semántica no ejecutada.'],
    ['progfte2_lexico.txt','6 errores léxicos; sintaxis y semántica no ejecutadas.'],
], [240,268])
p('Los 142 y 93 casos pertenecen a suites distintas, con cobertura parcialmente superpuesta; no se presentan como 235 casos únicos. Las cuatro comprobaciones de fuentes son evidencia adicional y no alteran esos contadores.', nota=True)
p('La ejecución puede repetirse con python -B Semantico/SemV3/pruebas_semantico_v3.py. El informe detallado está en Semantico/SemV3/output/resultados_semantico_v3.json. Las pruebas no garantizan ausencia de todo error posible.', nota=True)

pagina('12. Diagnósticos y limitaciones')
p('Cada diagnóstico conserva fase, línea, columna y mensaje. Las cadenas semánticas equivalentes a V1 se mantienen; los nuevos casos siguen el mismo estilo. Algunos ejemplos reales de progfte2.txt se resumen a continuación:')
errores = fuentes['progfte2.txt']['errores']
seleccion = [errores[i] for i in (0,2,13,14,17,21)]
tabla(['Línea:columna','Diagnóstico'], [[f"{e['linea']}:{e['columna']}",e['mensaje']] for e in seleccion], [89,419])
sub('Recuperación y propagación')
p('El léxico acumula errores y la cadena se detiene antes de la sintaxis si hay alguno. El sintáctico intenta continuar en límites de declaración o sentencia; si registra errores, devuelve None. El semántico sigue recorriendo sentencias y ambas ramas, pero propaga error para no agregar incompatibilidades derivadas de un mismo operando inválido.')
sub('Límites del alcance comprobado')
p('No se evalúan valores, división por cero, variables sin inicializar ni flujo de ejecución. Hay un único ámbito global. No se aceptan funciones, ciclos ni operadores distintos de los documentados. La recuperación sintáctica es acotada y puede producir mensajes derivados de una entrada muy incompleta.')
p('Las pruebas con fuentes no cubren todas las formas de corrupción manual de un JSON. Existen comprobaciones de nodos inválidos, pero no se afirma una validación exhaustiva del esquema AST. Los errores de entrada, como un archivo inexistente, no tienen una línea del lenguaje que pueda atribuirse.')
p('La rúbrica [2] incluye elementos fuera del alcance acordado y remite a la práctica 1. Antes de entregar, deben confirmarse esas decisiones con el docente; el resultado de las pruebas no sustituye esa aprobación.', nota=True)

pagina('13. Conclusiones')
sub('Conclusión general')
p('El desarrollo del analizador semántico permitió extender la validación estructural realizada en la práctica anterior. A partir del árbol sintáctico se incorporó la comprobación de declaraciones y tipos, lo que permite identificar instrucciones que respetan la gramática, pero contienen operaciones incompatibles. Un caso representativo es la suma de una cadena con un entero: su forma es reconocida por el parser y su incompatibilidad se detecta durante el recorrido semántico.')
p('Las correcciones de ubicación y comunicación entre fases resuelven problemas que no podían tratarse únicamente cambiando mensajes del semántico. El paso directo de tokens y AST evita depender de resultados antiguos; la separación de errores por fase permite saber qué comprobaciones llegaron a ejecutarse.')
p('Los resultados de 142/142 y 93/93 respaldan los casos documentados, incluidos programas negativos. Su interpretación debe mantenerse dentro del alcance: el analizador comprueba tipos, pero no ejecuta el fuente ni demuestra corrección de todos los programas posibles. Como continuación, conviene contrastar las reglas con la práctica 1 y ampliar pruebas solo cuando se incorporen requisitos nuevos.')
sub('Conclusiones personales: completar por cada integrante')
p('Este apartado requiere experiencias reales del equipo. No se atribuyen aprendizajes ni dificultades a personas que no proporcionaron su reflexión. Repetir la ficha siguiente por cada integrante y sustituir los campos antes de entregar.', nota=True)
tabla(['Campo','Contenido que debe completar el integrante'],[
    ['Nombre y matrícula','[Escribir nombre y matrícula]'],
    ['Aprendizaje principal','[Explicar qué comprendió sobre tipos, AST o pila semántica, con un ejemplo del proyecto.]'],
    ['Dificultad y solución','[Describir un problema que enfrentó y cómo participó en resolverlo.]'],
    ['Aportación personal','[Indicar la parte realizada, revisada o comprobada.]'],
    ['Mejora propuesta','[Proponer una mejora concreta y justificarla.]'],
], [124,384])
p('Sugerencia de redacción: convertir estas respuestas en uno o dos párrafos propios. Una conclusión personal debe relacionar una experiencia concreta con lo aprendido; no basta con repetir el objetivo de la práctica.', nota=True)

pagina('14. Referencias y preparación de entrega')
sub('Referencias bibliográficas y técnicas')
p('[1] Código fuente y pruebas del proyecto compiler. Revisión local del 16 de septiembre de 2026. Archivos: AnalizadorLexicoV2.py; AnalizadorSintacticoV2.py; AnalizadorSemanticoV2.py; AnalizadorSemanticoV3.py y sus suites. Fuente primaria de la gramática, acciones y resultados descritos.', nota=True)
p('[2] Instituto Tecnológico de Cd. Guzmán, Departamento de Sistemas y Computación. Guzmán S., Marco Antonio. Rúbrica: A. Semántico. Archivo proporcionado: U1 RUBRICA SEMANTICO ALUMNOS.pdf, 2 páginas; entrega ordinaria indicada: 18 de septiembre de 2026.', nota=True)
p('[3] Python Software Foundation. re - Regular expression operations. Documentación oficial de Python. Consulta: 16 de septiembre de 2026. https://docs.python.org/3/library/re.html', nota=True)
p('[4] Python Software Foundation. json - JSON encoder and decoder. Documentación oficial de Python. Consulta: 16 de septiembre de 2026. https://docs.python.org/3/library/json.html', nota=True)
p('[5] Python Software Foundation. Data Structures, apartado Using Lists as Stacks. Tutorial oficial de Python. Consulta: 16 de septiembre de 2026. https://docs.python.org/3/tutorial/datastructures.html', nota=True)
p('[6] Equipo del proyecto. Documentación del analizador sintáctico. Documento de la práctica anterior proporcionado por el equipo: DocumentacionAnalizadorSintactico.pdf, 14 páginas, sin fecha indicada en el texto. Antecedentes de integración léxica, gramática, árboles e implementación en Python.', nota=True)
sub('Correspondencia con los contenidos solicitados')
tabla(['Contenido','Ubicación en el reporte'],[
    ['Portada e índice','Páginas 1 y 2. Completar identificación.'],
    ['Introducción, desarrollo e implementación','Secciones 1, 4 y 10.'],
    ['Formato y gramática del lenguaje','Secciones 2 y 3.'],
    ['Esquemas de traducción y acciones semánticas','Secciones 5, 6 y 7.'],
    ['Árboles anotados y comprobaciones','Secciones 8, 9, 11 y 12.'],
    ['Conclusiones y referencias','Secciones 13 y 14. Completar reflexión personal.'],
], [244,264])
sub('Antes de subir a Moodle')
p('Completar materia, grupo, número de práctica, integrantes y matrículas; redactar una conclusión por integrante; verificar las exclusiones con el docente; revisar que el PDF corresponda al código entregado y usar el nombre y espacio de entrega indicados en Moodle. La fecha de elaboración no acredita una entrega en la plataforma.')
p('Este reporte se entrega como documento local para revisión. No se ha realizado ninguna carga a Moodle.', nota=True)


doc = SimpleDocTemplate(str(PDF), pagesize=(W,H), rightMargin=52, leftMargin=52,
                        topMargin=55, bottomMargin=55,
                        title='Reporte de práctica: Analizador semántico',
                        author='Equipo del proyecto compiler', subject='Léxico V2, sintáctico V2 y semántico V3')
doc.build(story, onFirstPage=pie, onLaterPages=pie)
reader = PdfReader(PDF)
if len(reader.pages) != len(titulos):
    raise RuntimeError(f'El índice requiere {len(titulos)} páginas; el PDF tiene {len(reader.pages)}. Ajustar diseño.')
for i, titulo in enumerate(titulos[1:],1):
    texto_pagina=reader.pages[i].extract_text()
    if titulo not in texto_pagina:
        raise RuntimeError(f'Sección fuera de página: {titulo}')
(HERE/'Reporte_Analizador_Semantico.md').write_text('\n'.join(md), encoding='utf-8')
paths = ['Lexico/AnalizadorLexicoV2.py','Sintactico/AnalizadorSintacticoV2.py',
         'Semantico/SemV2/AnalizadorSemanticoV2.py','Semantico/SemV3/AnalizadorSemanticoV3.py']
evidencia = dict(fecha=FECHA, suites={f'V{k}':dict(total=v['total'],aprobadas=v['aprobadas']) for k,v in resultados.items()},
                 fuentes=fuentes, archivos={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in paths},
                 paginas=len(reader.pages))
(HERE/'evidencia_reporte.json').write_text(json.dumps(evidencia,ensure_ascii=False,indent=2),encoding='utf-8')
print(f'PDF: {PDF}\nPáginas: {len(reader.pages)}\nMarkdown y evidencia: {HERE}')
