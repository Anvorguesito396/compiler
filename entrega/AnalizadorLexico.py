"""Léxico V2 basado en V1; conserva códigos, funciones y comentarios originales.

analizadorLexico devuelve las tuplas originales y errores. analizar_lexico adapta
esas tuplas a los tokens completos que utilizan el sintáctico V2 y semántico V3.
"""
import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re  # Modulo para trabajar con expresiones regulares

# ─────────────────────────────────────────────────────────────────────────────
#  PALABRAS RESERVADAS — mapea cada palabra clave a su tipo de token
# ─────────────────────────────────────────────────────────────────────────────
reservadas = {
    "programa": "PROGRAMA",   # Indica el inicio del bloque programa
    "inicio":   "INICIO",     # Marca el comienzo del cuerpo del programa
    "declarar": "DECLARAR",   # Palabra clave para declarar variables
    "fin":      "FIN",        # Marca el fin del programa
    "ent":      "TIPO",       # Tipo de dato entero
    "cad":      "TIPO",       # Tipo de dato cadena
    "bool":     "TIPO",       # Tipo de dato booleano
    "leer":     "LEER",       # Instruccion de entrada de datos
    "imprimir": "IMPRIMIR",   # Instruccion de salida de datos
    "si":       "SI",         # Inicio de estructura condicional
    "entonces": "ENTONCES",   # Rama verdadera de la condicional
    "sino":     "SINO",       # Rama falsa de la condicional
    "verdadero":"BOOL",       # Literal booleano verdadero
    "falso":    "BOOL"        # Literal booleano falso
}

# ─────────────────────────────────────────────────────────────────────────────
#  DEFINICION DE TOKENS — lista de tuplas (NOMBRE, PATRON_REGEX)
#  El orden importa: patrones mas especificos van primero
# ─────────────────────────────────────────────────────────────────────────────
tokens_def = [
    ("IGUAL",  r"=="),                    # Operador de comparacion igual
    ("ASIG",   r"="),                     # Operador de asignacion
    ("MAS",    r"\+"),                    # Operador suma
    ("MENOS",  r"-"),                     # Operador resta
    ("MUL",    r"\*"),                    # Operador multiplicacion
    ("DIV",    r"/"),                     # Operador division
    ("MAYOR",  r">"),                     # Operador mayor que
    ("MENOR",  r"<"),                     # Operador menor que
    ("IPAREN", r"\("),                    # Parentesis izquierdo
    ("DPAREN", r"\)"),                    # Parentesis derecho
    ("PYC",    r";"),                     # Punto y coma
    ("COMA",   r","),                     # Coma separadora
    ("CADENA", r'"[^"]*"'),               # Cadena entre comillas dobles
    ("NUMERO", r"[0-9]+"),                   # Numero entero
    ("ID",     r"[a-zA-Z][a-zA-Z0-9]*"), # Identificador valido
    ("SKIP",   r"[ \t\n]+"),              # Espacios y saltos de linea (se ignoran)
    ("ERROR",  r".")                      # Cualquier caracter no reconocido
]

# ─────────────────────────────────────────────────────────────────────────────
#  GRUPOS DE TOKENS — agrupa tokens del mismo tipo en una categoria comun
# ─────────────────────────────────────────────────────────────────────────────
grupos = {
    "IGUAL":  "OP",      # Comparacion → operador
    "ASIG":   "OP",      # Asignacion  → operador
    "MAS":    "OP",      # Suma        → operador
    "MENOS":  "OP",      # Resta       → operador
    "MUL":    "OP",      # Multiplicacion → operador
    "DIV":    "OP",      # Division    → operador
    "MAYOR":  "OP",      # Mayor que   → operador
    "MENOR":  "OP",      # Menor que   → operador
    "IPAREN": "SIGNO",   # Parentesis izquierdo → signo
    "DPAREN": "SIGNO",   # Parentesis derecho   → signo
    "PYC":    "SIGNO",   # Punto y coma         → signo
    "COMA":   "SIGNO",   # Coma                 → signo
    "NUMERO": "NUMERO",  # Numero permanece como NUMERO
    "CADENA": "CADENA",  # Cadena permanece como CADENA
}

# Construir el patron regex compuesto uniendo todos los patrones con grupos nombrados
tok_regex = "|".join(f"(?P<{nombre}>{regex})" for nombre, regex in tokens_def)


# ─────────────────────────────────────────────────────────────────────────────
#  OBTENER VALOR DEFAULT — retorna el valor inicial de un token segun su tipo
# ─────────────────────────────────────────────────────────────────────────────
def obtenerDefault(tipo, lexema):
    if tipo == "NUMERO":   # Los numeros inician en 0
        return 0
    if tipo == "CADENA":   # Las cadenas inician vacias
        return ""
    if tipo == "BOOL":     # Los booleanos inician en falso
        return False
    if tipo == "ID":       # Los identificadores sin asignacion inician en None
        return None
    return lexema          # Para operadores y signos, su valor es el propio lexema


# ─────────────────────────────────────────────────────────────────────────────
#  DEPURADO Y COMENTARIOS — conservar cadenas y posiciones del fuente
# ─────────────────────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class Token:
    tipo: str
    lexema: str
    linea: int
    columna: int


def diagnostico(fase, linea, columna, mensaje):
    return dict(fase=fase, linea=linea, columna=columna, mensaje=mensaje)


def eliminarComentarios(codigo, errores=None):
    """Reemplaza comentarios por espacios sin modificar cadenas ni posiciones."""
    errores = errores if errores is not None else []
    salida = list(codigo)
    pos, linea, columna = 0, 1, 1
    en_cadena = False
    while pos < len(codigo):
        c = codigo[pos]
        if c == '\n':
            linea, columna, en_cadena = linea + 1, 1, False
            pos += 1
            continue
        if c == '"':
            en_cadena = not en_cadena
        if not en_cadena and codigo.startswith('/*', pos):
            cierre = codigo.find('*/', pos + 2)
            if cierre < 0:
                errores.append(diagnostico('léxico', linea, columna, 'Comentario sin cierre */.'))
                cierre = len(codigo)
            else:
                cierre += 2
            for i in range(pos, cierre):
                if codigo[i] == '\n':
                    linea, columna = linea + 1, 1
                else:
                    salida[i] = ' '
                    columna += 1
            pos = cierre
            continue
        pos += 1
        columna += 1
    return ''.join(salida)


def generarDepurado(codigo):
    # El depurado es una presentación auxiliar, no la entrada del scanner.
    # Conservar separadores entre palabras y los espacios dentro de cadenas.
    return eliminarComentarios(codigo)


# ─────────────────────────────────────────────────────────────────────────────
#  ANALIZADOR LEXICO — recorre el fuente linea por linea y genera los tokens
# ─────────────────────────────────────────────────────────────────────────────
def analizadorLexico(codigo):
    errores = []  # Conservar errores para bloquear las fases posteriores.
    codigo = codigo.removeprefix('\ufeff').replace('\r\n', '\n').replace('\r', '\n')
    codigo = eliminarComentarios(codigo, errores)
    tokens         = []    # Lista donde se acumulan los tokens encontrados
    valorOP        = 100   # Codigo numerico inicial para operadores
    valorSIGNO     = 500   # Codigo numerico inicial para signos de puntuacion
    valorReservada = 1000  # Codigo numerico inicial para palabras reservadas
    ValorTipos     = 1200  # Codigo numerico inicial para literales (cadenas, numeros)
    valorID        = 1500  # Codigo numerico inicial para identificadores
    codigoAsignado = {}    # Diccionario que guarda el codigo ya asignado a cada lexema

    lineas_fuente = codigo.splitlines()  # Dividir el codigo en lista de lineas

    for num_linea, texto_linea in enumerate(lineas_fuente, start=1):  # Recorrer cada linea con su numero
        pos = 0  # Posicion actual dentro de la linea
        while pos < len(texto_linea):  # Avanzar caracter por caracter en la linea

            # Saltar espacios en blanco
            if texto_linea[pos].isspace():
                pos += 1
                continue

            # ── CASO 1: CADENA VALIDA — coincide con "..." completo ──────────
            m_cadena = re.match(r'"[^"]*"', texto_linea[pos:])  # Intentar matchear una cadena con comillas correctas
            if m_cadena:
                lexema = m_cadena.group()                 # Lexema completo incluyendo comillas
                valor  = lexema[1:-1]                     # Valor interno sin las comillas
                col    = pos + 1                          # Columna donde inicia (base 1)
                if lexema not in codigoAsignado:          # Si la cadena no tiene codigo asignado aun
                    codigoAsignado[lexema] = ValorTipos   # Asignarle el siguiente codigo disponible
                    ValorTipos += 1                       # Incrementar el contador de codigos de literales
                tokens.append(("CADENA", lexema, valor, num_linea, col, codigoAsignado[lexema]))  # Registrar el token
                pos += len(lexema)                        # Avanzar la posicion al final de la cadena
                continue

            # ── CASO 2: COMILLA HUERFANA — apertura o cierre sin su par ─────
            if texto_linea[pos] == '"':
                col = pos + 1  # Columna del error (base 1)

                errores.append(diagnostico('léxico', num_linea, col,
                    'Cadena sin comillas de cierre en la misma línea.'))
                break  # Recuperar en la siguiente línea; no inventar una cadena.

            # ── CASO 3: MATCH GENERAL — intentar reconocer cualquier otro token
            m = re.match(tok_regex, texto_linea[pos:])  # Aplicar el regex compuesto
            if m:
                tipo   = m.lastgroup   # Nombre del grupo que matcheo
                lexema = m.group()     # Texto reconocido
                col    = pos + 1       # Columna (base 1)

                # ── CASO 4: ID CON CARACTER INVALIDO PEGADO ─────────────────
                # También revisar números: 12abc no son dos tokens válidos.
                if tipo in ("ID", "NUMERO"):
                    proxima_pos = pos + len(lexema)
                    while (proxima_pos < len(texto_linea)
                           and not texto_linea[proxima_pos].isspace()
                           and texto_linea[proxima_pos] not in '=+-*/><();,"'):
                        proxima_pos += 1
                    if proxima_pos != pos + len(lexema):
                        bad_id = texto_linea[pos:proxima_pos]
                        errores.append(diagnostico('léxico', num_linea, col,
                            f'Identificador o número inválido: {bad_id!r}.'))
                        pos = proxima_pos
                        continue

                # ── CASO 5: ERROR GENERAL — caracter no reconocido (@, #, etc.)
                if tipo == "ERROR":
                    errores.append(diagnostico('léxico', num_linea, col,
                        f'Carácter inválido: {lexema!r}.'))
                    pos += len(lexema)
                    continue  # No eliminar comas ni tokens anteriores.

                # ── CASO 6: REGISTRO NORMAL DE TOKEN VALIDO ─────────────────
                pos += len(lexema)         # Avanzar la posicion al final del token
                if tipo == "SKIP":         # Los espacios se ignoran, no se registran
                    continue

                if tipo == "ID" and lexema in reservadas:  # Verificar si el ID es palabra reservada
                    tipo = "Reservada"                     # Reclasificar como reservada

                if tipo == "ID":
                    if lexema not in codigoAsignado:          # Si el ID no tiene codigo aun
                        codigoAsignado[lexema] = valorID      # Asignar siguiente codigo de ID
                        valorID += 1                          # Incrementar contador de IDs
                    tokens.append((tipo, lexema, None, num_linea, col, codigoAsignado[lexema]))  # Registrar ID

                elif tipo == "NUMERO":
                    valor = lexema                       # Conservar literal entero sin limitar su longitud
                    if lexema not in codigoAsignado:          # Si el numero no tiene codigo aun
                        codigoAsignado[lexema] = ValorTipos   # Asignar siguiente codigo de literal
                        ValorTipos += 1                       # Incrementar contador de literales
                    tokens.append((tipo, lexema, valor, num_linea, col, codigoAsignado[lexema]))  # Registrar NUMERO

                else:
                    tipo_agrupado = grupos.get(tipo, tipo)    # Obtener la categoria agrupada del token
                    if lexema not in codigoAsignado:          # Si el lexema no tiene codigo aun
                        if tipo_agrupado == "OP":
                            codigoAsignado[lexema] = valorOP      # Asignar codigo de operador
                            valorOP += 1                          # Incrementar contador de operadores
                        elif tipo_agrupado == "SIGNO":
                            codigoAsignado[lexema] = valorSIGNO   # Asignar codigo de signo
                            valorSIGNO += 1                       # Incrementar contador de signos
                        elif tipo == "Reservada":
                            codigoAsignado[lexema] = valorReservada  # Asignar codigo de reservada
                            valorReservada += 1                      # Incrementar contador de reservadas
                    tokens.append((tipo_agrupado, lexema, None, num_linea, col, codigoAsignado.get(lexema, 0)))  # Registrar token
            else:
                pos += 1  # Caracter no reconocido por ningun patron, avanzar

    return tokens, errores  # Retornar tokens y diagnósticos de esta ejecución


def generarTablaSimbolos(tokens):
    tabla_list = []  # Lista ordenada de entradas de la tabla
    tabla_map  = {}  # Mapa de lexema a indice para busqueda rapida
    asignados  = {}  # Valores asignados detectados en el fuente (id = valor)

    # ── Pasada 1: detectar asignaciones del tipo  id = valor ─────────────────
    j = 0
    while j < len(tokens):  # Recorrer todos los tokens buscando patrones de asignacion
        tipo, lexema, valor, linea, col, valorEspecial = tokens[j]  # Desempacar el token actual
        if tipo == "ID":  # Solo interesa si el token es un identificador
            if (j + 1 < len(tokens) and tokens[j + 1][0] == "ASIG" and   # El siguiente es =
                    j + 2 < len(tokens) and tokens[j + 2][0] in ("NUMERO", "CADENA", "BOOL")):  # El de despues es un valor
                asignados[lexema] = tokens[j + 2][2]  # Guardar el valor semantico asignado al ID
        j += 1  # Avanzar al siguiente token

    # ── Pasada 2: insertar cada token unico en la tabla ──────────────────────
    for tipo, lexema, valor, linea, col, valorEspecial in tokens:  # Recorrer todos los tokens

        if lexema in tabla_map:  # Si el lexema ya fue registrado en la tabla
            idx    = tabla_map[lexema] - 1         # Obtener el indice real en tabla_list (base 0)
            entrada = list(tabla_list[idx])         # Convertir la tupla a lista para poder modificarla
            if asignados.get(lexema) is not None and entrada[3] is None:  # Si hay valor asignado y la entrada aun no lo tiene
                entrada[3]      = asignados[lexema]  # Actualizar el valor de la entrada
                tabla_list[idx] = tuple(entrada)     # Volver a convertir a tupla y guardar
            continue  # No agregar duplicado, pasar al siguiente token

        # Determinar el valor que se guardara en la tabla para este token
        if tipo == "ID":
            val_tab = asignados.get(lexema, obtenerDefault(tipo, lexema))  # Valor asignado o default
        elif tipo in ("NUMERO", "CADENA", "BOOL"):
            val_tab = valor                          # Usar el valor semantico real del literal
        else:
            val_tab = obtenerDefault(tipo, lexema)   # Para operadores y signos, usar el lexema

        i = len(tabla_list) + 1       # El indice en la tabla empieza en 1
        tabla_map[lexema] = i         # Registrar el indice del lexema para referencias futuras
        tabla_list.append((i, tipo, lexema, val_tab, linea, col, valorEspecial))  # Agregar la entrada a la tabla

    return tabla_list, tabla_map  # Retornar la tabla y el mapa de indices


# ─────────────────────────────────────────────────────────────────────────────
#  ADAPTADOR — comunica las tuplas originales con las fases siguientes
def analizar_lexico(codigo):
    """Adaptador de tuplas originales a tokens completos, sin archivos intermedios."""
    originales, errores = analizadorLexico(codigo)
    tipos = {lexema: nombre for nombre, patron in tokens_def
             for lexema in ('==', '=', '+', '-', '*', '/', '>', '<', '(', ')', ';', ',')
             if re.fullmatch(patron, lexema) and nombre not in ('ERROR', 'SKIP')}
    tokens = [Token(reservadas.get(lexema, tipos.get(lexema, tipo)), lexema, linea, col)
              for tipo, lexema, valor, linea, col, especial in originales]
    normalizado = codigo.removeprefix('\ufeff').replace('\r\n', '\n').replace('\r', '\n')
    tokens.append(Token('EOF', '', normalizado.count('\n') + 1,
                        len(normalizado.rsplit('\n', 1)[-1]) + 1))
    return tokens, errores


def tabla_lexica(tokens):
    """Tabla informativa de lexemas únicos. El parser usa los tokens completos."""
    tabla = {}
    for t in tokens:
        if t.tipo != 'EOF':
            tabla.setdefault(t.lexema, dict(tipo=t.tipo, lexema=t.lexema, ocurrencias=[]))['ocurrencias'].append(
                dict(linea=t.linea, columna=t.columna))
    return list(tabla.values())


# ─────────────────────────────────────────────────────────────────────────────
#  FUNCION PRINCIPAL — coordina todas las etapas del analisis
# ─────────────────────────────────────────────────────────────────────────────
def analizarArchivoFuente(filename, salida=None):
    salida = Path(salida) if salida is not None else Path(__file__).parent / 'output'
    try:
        # Abrir el archivo fuente en modo lectura; conservar sus posiciones.
        fuente = Path(filename)
        if not fuente.is_absolute():
            fuente = Path(__file__).resolve().parent.parent / fuente
        content = fuente.read_text(encoding='utf-8-sig')
        tokens, errores = analizar_lexico(content)
    except (OSError, UnicodeError) as e:
        tokens, errores = [], [diagnostico('entrada', None, None, str(e))]
    salida.mkdir(parents=True, exist_ok=True)
    datos = dict(exito=not errores, tokens=[asdict(t) for t in tokens], tabla=tabla_lexica(tokens), errores=errores)
    # JSON conserva cadenas vacías, espacios y cada aparición sin reconstrucciones.
    (salida / 'progfte.lex.json').write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding='utf-8')
    return datos


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('fuente', type=Path, nargs='?', default=Path('progfte2.txt'))
    cli.add_argument('--salida', type=Path, default=Path(__file__).parent / 'output')
    args = cli.parse_args()
    datos = analizarArchivoFuente(args.fuente, args.salida)
    tokens, errores = datos['tokens'], datos['errores']
    print(f'Tokens: {len(tokens)}; errores: {len(errores)}.')
    for e in errores:
        print(e)
    return int(bool(errores))


if __name__ == '__main__':
    raise SystemExit(main())
