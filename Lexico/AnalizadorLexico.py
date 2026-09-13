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
    ("NUMERO", r"\d+"),                   # Numero entero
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
#  GENERAR DEPURADO — elimina comentarios y colapsa todo en una sola linea
# ─────────────────────────────────────────────────────────────────────────────
def generarDepurado(codigo):
    codigo = re.sub(r"/\*.*?\*/", "", codigo, flags=re.DOTALL)  # Eliminar comentarios /* ... */
    codigo = re.sub(r"[ \t\n\r]+", "", codigo)                  # Eliminar todos los espacios y saltos de linea
    return codigo


# ─────────────────────────────────────────────────────────────────────────────
#  ELIMINAR COMENTARIOS — solo elimina /* ... */, conserva espacios y saltos
#  Se usa antes del analisis lexico para mantener numeros de linea y columna
# ─────────────────────────────────────────────────────────────────────────────
def eliminarComentarios(codigo):
    return re.sub(r"/\*.*?\*/", "", codigo, flags=re.DOTALL)  # Sustituir comentarios por vacio


# ─────────────────────────────────────────────────────────────────────────────
#  ANALIZADOR LEXICO — recorre el fuente linea por linea y genera los tokens
# ─────────────────────────────────────────────────────────────────────────────
def analizadorLexico(codigo):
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

                # Retroceder y eliminar todos los tokens de la misma linea que
                # pertenezcan a la expresion actual, hasta encontrar un limite
                LIMITES = {',', '(', ')', ';', '='}  # Caracteres que delimitan expresiones
                while (tokens and
                       tokens[-1][3] == num_linea and   # El token es de esta misma linea
                       tokens[-1][1] not in LIMITES):   # El token no es un delimitador
                    tokens.pop()  # Eliminar el token de la expresion con error

                # Si el ultimo token que quedo es una coma, eliminarla tambien
                if tokens and tokens[-1][1] == ',':
                    tokens.pop()  # Eliminar la coma que quedaria suelta

                print(f"  [Error lexico] linea {num_linea}, col {col}: ID '\"' no valido. Se descarta.")
                pos += 1  # Saltar la comilla huerfana
                # Avanzar hasta el proximo separador para continuar el analisis
                while pos < len(texto_linea) and texto_linea[pos] not in ",+;)":
                    pos += 1
                continue

            # ── CASO 3: MATCH GENERAL — intentar reconocer cualquier otro token
            m = re.match(tok_regex, texto_linea[pos:])  # Aplicar el regex compuesto
            if m:
                tipo   = m.lastgroup   # Nombre del grupo que matcheo
                lexema = m.group()     # Texto reconocido
                col    = pos + 1       # Columna (base 1)

                # ── CASO 4: ID CON CARACTER INVALIDO PEGADO ─────────────────
                if tipo == "ID":
                    proxima_pos = pos + len(lexema)          # Posicion justo despues del ID
                    resto_linea = texto_linea[proxima_pos:]  # Texto que sigue al ID

                    # Sub-caso 4a: ID pegado a comilla sin par (ej: hola")
                    if resto_linea.startswith('"') and not re.match(r'"[^"]*"', resto_linea):
                        # Retroceder y eliminar tokens de la expresion actual
                        LIMITES = {',', '(', ')', ';', '='}  # Limites de expresion
                        while (tokens and
                               tokens[-1][3] == num_linea and   # Misma linea
                               tokens[-1][1] not in LIMITES):   # No es delimitador
                            tokens.pop()  # Eliminar token de la expresion erronea
                        if tokens and tokens[-1][1] == ',':
                            tokens.pop()  # Eliminar coma suelta si quedo expuesta

                        inicio_err = pos          # Guardar inicio del fragmento erroneo
                        pos = proxima_pos + 1     # Saltar el ID y la comilla rota
                        # Avanzar hasta el proximo separador
                        while pos < len(texto_linea) and texto_linea[pos] not in ",+;)":
                            pos += 1

                        bad_id = texto_linea[inicio_err:pos]  # Extraer el fragmento erroneo
                        print(f"  [Error lexico] linea {num_linea}, col {col}: ID '{bad_id}' no valido. Se descarta.")
                        continue

                    # Sub-caso 4b: ID con caracter invalido pegado (ej: y@yo)
                    if proxima_pos < len(texto_linea):
                        sig_char = texto_linea[proxima_pos]  # Caracter inmediatamente despues del ID
                        if not sig_char.isspace() and sig_char not in ";=+*/><(),":  # No es separador valido
                            if tokens and tokens[-1][1] == ',':
                                tokens.pop()  # Eliminar coma previa suelta
                            inicio_err = pos  # Guardar inicio del fragmento erroneo
                            # Avanzar hasta encontrar un separador valido
                            while pos < len(texto_linea) and not re.match(r'[ \t\n\r;=+*/><(),]', texto_linea[pos]):
                                pos += 1
                            bad_id = texto_linea[inicio_err:pos]  # Extraer el fragmento erroneo
                            print(f"  [Error lexico] linea {num_linea}, col {col}: ID '{bad_id}' no valido. Se descarta.")
                            continue

                # ── CASO 5: ERROR GENERAL — caracter no reconocido (@, #, etc.)
                if tipo == "ERROR":
                    if tokens and tokens[-1][1] == ',':
                        tokens.pop()  # Eliminar coma previa suelta
                    inicio_err = pos  # Guardar inicio del bloque erroneo
                    # Avanzar hasta encontrar un separador valido
                    while pos < len(texto_linea) and not re.match(r'[ \t\n\r;=+*/><(),]', texto_linea[pos]):
                        pos += 1
                    bad_block = texto_linea[inicio_err:pos]  # Extraer el bloque erroneo
                    print(f"  [Error lexico] linea {num_linea}, col {col}: ID '{bad_block}' no valido. Se descarta.")
                    continue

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
                    valor = int(lexema)                       # Convertir el lexema a entero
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

    return tokens  # Retornar la lista completa de tokens encontrados


# ─────────────────────────────────────────────────────────────────────────────
#  TABLA DE SIMBOLOS — construye la tabla con todos los tokens unicos
#  Retorna:
#    tabla_list : list[(i, tipo, lexema, valor, linea, col, valorEspecial)]
#    tabla_map  : dict{lexema -> i}
# ─────────────────────────────────────────────────────────────────────────────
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
#  FUNCION PRINCIPAL — coordina todas las etapas del analisis
# ─────────────────────────────────────────────────────────────────────────────
def analizarArchivoFuente(filename):
    try:
        with open(filename, 'r', encoding='utf-8') as f:  # Abrir el archivo fuente en modo lectura
            content = f.read()                            # Leer todo el contenido del archivo

        print(f"\n{'='*55}")
        print(f"  Analizando: {filename}")  # Mostrar el nombre del archivo que se esta procesando
        print(f"{'='*55}")

        # ── 1. Guardar depurado (una sola linea sin espacios ni comentarios) ─
        depurado = generarDepurado(content)                        # Generar version depurada del codigo
        with open("progfte.dep", "w", encoding="utf-8") as f:     # Crear el archivo de salida .dep
            f.write(depurado)                                      # Escribir el codigo depurado
        print(f"\n   Depurado guardado  ->  progfte.dep")

        # ── 2. Preprocesar: quitar comentarios conservando espacios/lineas ───
        fuente_limpio = eliminarComentarios(content)  # Eliminar comentarios conservando la estructura

        # ── 3. Analisis lexico sobre el fuente preprocesado ──────────────────
        print("\n-- Analisis lexico --")
        tokens = analizadorLexico(fuente_limpio)          # Ejecutar el analizador lexico
        print(f"   {len(tokens)} tokens encontrados")

        # ── 4. Construir la tabla de simbolos ────────────────────────────────
        tabla_list, tabla_map = generarTablaSimbolos(tokens)  # Generar tabla de simbolos

        # ── 5. Guardar .tok — formato <TIPO, codigoEspecial> ─────────────────
        with open("progfte.tok", "w", encoding="utf-8") as f:  # Crear el archivo de salida .tok
            for tipo, lexema, valor, linea, col, valorEspecial in tokens:  # Recorrer cada token
                i = tabla_map.get(lexema, "-")                 # Obtener el indice del lexema en la tabla
                f.write(f"<{tipo}, {valorEspecial}>\n")        # Escribir el token en formato <TIPO, codigo>
        print(f"   {len(tokens)} tokens guardados   ->  progfte.tok")

        # ── 6. Guardar .tab — tabla de simbolos completa ─────────────────────
        with open("progfte.tab", "w", encoding="utf-8") as f:  # Crear el archivo de salida .tab
            f.write(                                            # Escribir encabezado de la tabla
                f"{'i':<5} {'Tipo':<12} {'Lexema':<15} {'Valor':<15} "
                f"{'Linea':<7} {'Col':<5} {'Valor Especial'}\n"
            )
            f.write("-" * 62 + "\n")  # Linea separadora del encabezado
            for i, tipo, lexema, valor, linea, col, valorEspecial in tabla_list:  # Recorrer cada entrada
                f.write(                                        # Escribir la entrada formateada
                    f"{i:<5} {tipo:<12} {lexema:<15} {str(valor):<15} "
                    f"{linea:<7} {col:<5} {str(valorEspecial):<15}\n"
                )
        print(f"   {len(tabla_list)} entradas guardadas ->  progfte.tab")
        print(f"\n{'='*55}\n")

    except FileNotFoundError:  # El archivo fuente no existe
        print(f"\n  Error: archivo '{filename}' no encontrado.")
    except Exception as e:     # Cualquier otro error inesperado
        import traceback
        print(f"\n  Error inesperado: {e}")
        traceback.print_exc()  # Imprimir la traza completa del error para depuracion


# ─────────────────────────────────────────────────────────────────────────────
#  PUNTO DE ENTRADA
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    archivoFuente = "progfte.txt"          # Nombre del archivo fuente a analizar
    analizarArchivoFuente(archivoFuente)   # Iniciar el proceso de analisis