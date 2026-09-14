import re

# ─────────────────────────────────────────────────────────────────────────────
#  MAPEO lexema → tipo que espera el parser
# ─────────────────────────────────────────────────────────────────────────────
LEXEMA_A_TIPO = {
    "programa":  "PROGRAMA",
    "inicio":    "INICIO",
    "declarar":  "DECLARAR",
    "fin":       "FIN",
    "leer":      "LEER",
    "imprimir":  "IMPRIMIR",
    "si":        "SI",
    "entonces":  "ENTONCES",
    "sino":      "SINO",
    "verdadero": "BOOL",
    "falso":     "BOOL",
    "ent":       "TIPO",
    "cad":       "TIPO",
    "bool":      "TIPO",
    "==":        "IGUAL",
    "=":         "ASIG",
    "+":         "MAS",
    "-":         "MENOS",
    "*":         "MUL",
    "/":         "DIV",
    ">":         "MAYOR",
    "<":         "MENOR",
    "(":         "IPAREN",
    ")":         "DPAREN",
    ";":         "PYC",
    ",":         "COMA",
}


# ─────────────────────────────────────────────────────────────────────────────
#  LEER TABLA DE SÍMBOLOS
#  Retorna por_codigo: { valorEspecial -> (tipo_parser, lexema) }
# ─────────────────────────────────────────────────────────────────────────────
def leer_tabla_simbolos(ruta_archivo):
    por_codigo = {}
    with open(ruta_archivo, 'r', encoding='utf-8') as f:
        lineas = f.readlines()
    for linea in lineas[2:]:
        partes = linea.split()
        if len(partes) < 7:
            continue
        try:
            tipo_lexico    = partes[1]
            valor_especial = int(partes[-1])  # siempre el ultimo campo
            # Linea del fuente: para CADENA con espacios los indices se desplazan
            # La linea siempre es partes[-3] (Linea Col ValorEspecial al final)
            num_linea = int(partes[-3])
        except (ValueError, IndexError):
            num_linea = -1
        # El lexema puede tener espacios (ej: "Hola mundo")
        import re
        if tipo_lexico == "CADENA":
            m = re.search(r'(".*?")', linea)
            lexema = m.group(1) if m else partes[2]
        else:
            lexema = partes[2]

        if tipo_lexico in ("NUMERO", "CADENA", "BOOL", "ID"):
            tipo_parser = tipo_lexico
        else:
            tipo_parser = LEXEMA_A_TIPO.get(lexema, tipo_lexico)
        por_codigo[valor_especial] = (tipo_parser, lexema, num_linea)
    return por_codigo


# ─────────────────────────────────────────────────────────────────────────────
#  LEER TOKENS
#
#  El léxico da un código NUEVO a cada ocurrencia de cualquier token, aunque
#  el lexema se repita.  La tabla solo guarda la primera ocurrencia de cada
#  lexema único.
#
#  Para resolver los códigos "desconocidos" (2ª, 3ª… ocurrencia), simulamos
#  el comportamiento del léxico: recorremos el .tok en orden y, cada vez que
#  vemos un código que aún no conocemos, le asignamos el mismo lexema que el
#  código registrado cuyo LEXEMA apareció más recientemente para ese mismo
#  tipo léxico.  Esto es equivalente a mantener un "último lexema visto por
#  tipo", que es exactamente lo que haría el léxico al reusar la misma entrada
#  de tabla para repeticiones.
#
#  Pero como los SIGNO tienen VARIOS lexemas distintos (;  (  )  ,) que se
#  asignan de forma intercalada, necesitamos algo más preciso:
#  Reconstruimos un mapa completo código→lexema recorriendo el .tok y
#  comparando con la tabla: el primer código nuevo de tipo SIGNO que vemos
#  después del código 500 (=';') y antes del 503 (='(') debe ser otro ';'.
#  En general: el código nuevo pertenece al mismo lexema que el último código
#  CONOCIDO del mismo tipo que apareció en el .tok justo antes.
# ─────────────────────────────────────────────────────────────────────────────
def _lineas_reales_fuente(ruta_fuente="progfte.txt"):
    """Lee el archivo fuente y devuelve una lista con la linea real
    de cada token en el orden en que aparecen, igual que el lexico."""
    import re as _re
    try:
        with open(ruta_fuente, "r", encoding="utf-8") as f:
            lineas = f.readlines()
    except FileNotFoundError:
        return []
    resultado = []
    for num_linea, texto in enumerate(lineas, 1):
        texto = _re.sub(r'/\*.*?\*/', '', texto)  # eliminar comentarios
        for m in _re.finditer(r'"[^"]*"|\w+|==|[=+\-*/><(),;]', texto):
            resultado.append(num_linea)
    return resultado


def leer_tokens(ruta_tok, ruta_tab):
    por_codigo = leer_tabla_simbolos(ruta_tab)

    with open(ruta_tok, 'r', encoding='utf-8') as f:
        contenido = f.read()

    pares = re.findall(r'<(\w+),\s*(\d+)>', contenido)

    # Lineas reales del fuente en orden de aparicion
    lineas_reales = _lineas_reales_fuente()

    # Mapa extendido: empezar con lo que ya sabemos
    mapa = dict(por_codigo)

    # Último (tipo_parser, lexema) visto por tipo_lexico
    ultimo_conocido: dict[str, tuple[str, str]] = {}

    tokens = []
    for idx, (tipo_lexico, codigo_str) in enumerate(pares):
        codigo = int(codigo_str)
        # Linea real: usar la posicion en el fuente si esta disponible
        linea_real = lineas_reales[idx] if idx < len(lineas_reales) else -1

        if codigo in mapa:
            tp, lex, _ = mapa[codigo]
            ultimo_conocido[tipo_lexico] = (tp, lex, linea_real)
        else:
            if tipo_lexico in ultimo_conocido:
                tp, lex = ultimo_conocido[tipo_lexico]
            else:
                tp, lex = tipo_lexico, str(codigo)
            mapa[codigo] = (tp, lex, linea_real)

        tokens.append((tp, codigo, linea_real))

    # Eliminar comas consecutivas que deja el lexico al borrar IDs con error
    tokens_limpios = []
    for i, tok in enumerate(tokens):
        if tok[0] == "COMA" and tokens_limpios and tokens_limpios[-1][0] == "COMA":
            continue  # saltar coma duplicada
        tokens_limpios.append(tok)

    return tokens_limpios, mapa


# ─────────────────────────────────────────────────────────────────────────────
#  ANALIZADOR SINTÁCTICO
# ─────────────────────────────────────────────────────────────────────────────
class AnalizadorSintactico:
    """
    programa      → PROGRAMA ID DECLARAR declaraciones INICIO sentencias FIN
    declaraciones → (TIPO ID PYC)*
    sentencias    → sentencia*
    sentencia     → asignacion | leer | imprimir | si_stmt
    asignacion    → ID ASIG expresion PYC
    leer          → LEER IPAREN ID DPAREN PYC
    imprimir      → IMPRIMIR IPAREN expresion DPAREN PYC
    si_stmt       → SI IPAREN condicion DPAREN ENTONCES sentencias (SINO sentencias)? FIN
    condicion     → expresion (IGUAL|MAYOR|MENOR) expresion
    expresion     → termino ((MAS|MENOS) termino)*
    termino       → factor ((MUL|DIV) factor)*
    factor        → NUMERO | ID | BOOL | CADENA | IPAREN expresion DPAREN
    """

    def __init__(self, tokens, mapa=None):
        self.tokens      = tokens
        self.pos         = 0
        self.errores     = []
        self.mapa        = mapa or {}
        self.declarados    = set()   # nombres de variables declaradas
        self.no_declaradas = []      # IDs usados pero no declarados
        self.en_cascada    = False   # True cuando ya se registro un error y aun no se sincronizo

    def lexema(self, codigo):
        entrada = self.mapa.get(codigo)
        return entrada[1] if entrada else str(codigo)

    def linea_token(self, codigo):
        """Devuelve el numero de linea del token dado su codigo."""
        entrada = self.mapa.get(codigo)
        return entrada[2] if entrada and len(entrada) > 2 else -1

    def token_actual(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else ("EOF", -1, -1)

    def tipo_actual(self):
        return self.token_actual()[0]

    def linea_actual(self):
        """Devuelve la linea mas probable del token actual.
        Para tokens con linea heredada (IDs, signos repetidos), busca hacia
        atras el token con linea confiable mas cercano."""
        tok = self.token_actual()
        if len(tok) > 2 and tok[2] > 0:
            return tok[2]
        # Buscar hacia atras un token con linea confiable
        for i in range(self.pos - 1, max(self.pos - 10, -1), -1):
            t = self.tokens[i]
            if len(t) > 2 and t[2] > 0:
                return t[2]
        return -1

    def consumir(self, tipo_esperado):
        tok = self.token_actual()
        if tok[0] == tipo_esperado:
            self.en_cascada = False  # consumo exitoso, resetear bandera
            self.pos += 1
            return tok
        if not self.en_cascada:
            MENSAJES = {
                "IPAREN":  "falta paréntesis de apertura '('",
                "DPAREN":  "falta paréntesis de cierre ')'",
                "PYC":     "falta punto y coma ';'",
                "ASIG":    "falta operador de asignación '='",
                "ENTONCES":"falta palabra reservada 'entonces'",
                "INICIO":  "falta palabra reservada 'inicio'",
                "FIN":     "falta palabra reservada 'fin'",
                "DECLARAR":"falta palabra reservada 'declarar'",
                "ID":      f"se esperaba un identificador pero se encontró '{self.lexema(tok[1])}'",
            }
            msg = MENSAJES.get(tipo_esperado,
                f"se esperaba '{tipo_esperado}' pero se encontró '{tok[0]}'")
            nlin = tok[2] if len(tok) > 2 and tok[2] > 0 else self.linea_token(tok[1])
            linea_str = f"Línea {nlin}" if nlin > 0 else f"Token #{self.pos}"
            self.errores.append(f"{linea_str}: {msg}")
            self.en_cascada = True
        return None

    def error(self, msg):
        if self.en_cascada:
            return
        tok = self.token_actual()
        nlin = tok[2] if len(tok) > 2 and tok[2] > 0 else self.linea_token(tok[1])
        linea_str = f"Línea {nlin}" if nlin > 0 else f"Token #{self.pos}"
        self.errores.append(f"{linea_str}: {msg}")
        self.en_cascada = True

    def sincronizar(self, *tipos):
        # Tokens que inician sentencias nuevas — nunca consumirlos al sincronizar
        inicio_sentencia = {"LEER", "IMPRIMIR", "SI", "FIN", "SINO", "INICIO"}
        while self.tipo_actual() not in tipos and self.tipo_actual() != "EOF":
            if self.tipo_actual() in inicio_sentencia:
                break  # no consumir tokens que inician sentencias validas
            self.pos += 1
        self.en_cascada = False  # tras sincronizar, permitir nuevos errores

    # ── reglas ──────────────────────────────────────────────────────────────
    def parsear(self):
        nodo = self.r_programa()
        if self.tipo_actual() != "EOF":
            self.error(f"Se esperaba fin de archivo pero encontró '{self.tipo_actual()}'")
        return nodo

    def r_programa(self):
        nodo = {"tipo": "programa"}
        self.consumir("PROGRAMA")
        tok_id = self.consumir("ID")
        nodo["nombre"] = self.lexema(tok_id[1]) if tok_id else "<desconocido>"
        self.consumir("DECLARAR")
        nodo["declaraciones"] = self.r_declaraciones()
        self.consumir("INICIO")
        nodo["sentencias"] = self.r_sentencias()
        self.consumir("FIN")
        return nodo

    def r_declaraciones(self):
        decls = []
        while self.tipo_actual() == "TIPO":
            tok_tipo = self.consumir("TIPO")

            # Primera variable obligatoria + opcional inicializacion
            tok_id = self.consumir("ID")
            valor_inicial = None
            if self.tipo_actual() == "ASIG":
                self.consumir("ASIG")
                tok_val = self.token_actual()
                if tok_val[0] in ("NUMERO", "CADENA", "BOOL", "ID"):
                    self.pos += 1
                    valor_inicial = self.lexema(tok_val[1])
                else:
                    self.error(f"Valor de inicializacion invalido: '{tok_val[0]}'")
            if tok_tipo and tok_id:
                nombre = self.lexema(tok_id[1])
                self.declarados.add(nombre)
                _linea_decl = tok_id[2] if tok_id[2] > 0 else self.linea_token(tok_id[1])
                decls.append({
                    "tipo_dato": self.lexema(tok_tipo[1]),
                    "nombre":    nombre,
                    "valor":     valor_inicial,
                    "linea":     _linea_decl
                })

            # Variables adicionales: (COMA ID (ASIG valor)?)*
            while self.tipo_actual() == "COMA":
                self.consumir("COMA")
                tok_id = self.consumir("ID")
                valor_inicial = None
                if self.tipo_actual() == "ASIG":
                    self.consumir("ASIG")
                    tok_val = self.token_actual()
                    if tok_val[0] in ("NUMERO", "CADENA", "BOOL", "ID"):
                        self.pos += 1
                        valor_inicial = self.lexema(tok_val[1])
                    else:
                        self.error(f"Valor de inicializacion invalido: '{tok_val[0]}'")
                if tok_tipo and tok_id:
                    nombre = self.lexema(tok_id[1])
                    self.declarados.add(nombre)
                    decls.append({
                        "tipo_dato": self.lexema(tok_tipo[1]),
                        "nombre":    nombre,
                        "valor":     valor_inicial,
                        "linea":     -1
                    })

            self.consumir("PYC")
        return decls

    def r_sentencias(self):
        stmts = []
        inicios = {"ID", "LEER", "IMPRIMIR", "SI"}
        ultimo_tipo = None
        while self.tipo_actual() in inicios:
            # Si el token actual es ID pero el anterior también era parte de una
            # expresión (el ultimo stmt fue asignacion), podría ser operando huérfano.
            # Se detecta si el token ID viene justo después de una expresión sin PYC.
            s = self.r_sentencia()
            if s:
                stmts.append(s)
        return stmts

    def r_sentencia(self):
        t = self.tipo_actual()
        if t == "ID":       return self.r_asignacion()
        if t == "LEER":     return self.r_leer()
        if t == "IMPRIMIR": return self.r_imprimir()
        if t == "SI":       return self.r_si()
        self.error(f"Sentencia inesperada: '{t}'")
        self.sincronizar("PYC", "FIN", "EOF")
        if self.tipo_actual() == "PYC":
            self.pos += 1
        return None

    def r_asignacion(self):
        tok_id = self.consumir("ID")
        nombre_var = self.lexema(tok_id[1]) if tok_id else "?"
        if tok_id and self.declarados and nombre_var not in self.declarados and not self.en_cascada:
            nlin = self.linea_token(tok_id[1])
            linea_str = f"Línea {nlin}" if nlin > 0 else f"Token #{self.pos - 1}"
            self.errores.append(f"{linea_str}: identificador '{nombre_var}' no declarado")
            self.no_declaradas.append(nombre_var)
            self.en_cascada = True
        
        self.consumir("ASIG")
        self.en_cascada = False  # Resetear para que la expresión reporte sus propios errores
        _linea_asig = self.linea_actual()  # Guardar línea base de la asignación
        
        expr = self.r_expresion()
        
        # ─────────────────────────────────────────────────────────────────────
        #  ZONA DE AUDITORÍA DE CIERRE DE SENTENCIA (Tu red de seguridad)
        # ─────────────────────────────────────────────────────────────────────
        # Forzamos False aquí para asegurar que el fin de la asignación se audite
        # estrictamente, incluso si la expresión interna venía rota.
        self.en_cascada = False 

        # CASO 1: Detectar paréntesis de cierre huérfano al final: x = 7 + 8 * 9);
        if self.tipo_actual() == "DPAREN":
            _nlin = self.linea_actual()
            _lstr = f"Línea {_nlin}" if _nlin > 0 else f"Token #{self.pos}"
            self.errores.append(f"{_lstr}: paréntesis de cierre ')' sin apertura '('")
            self.pos += 1  # Consumir el ')' para intentar avanzar hacia el ';'

        # CASO 2: Volver a validar si quedó algún operando/factor huérfano suelto
        if self.tipo_actual() in ("NUMERO", "ID", "BOOL", "CADENA", "IPAREN"):
            _nlin = self.linea_actual()
            _lstr = f"Línea {_nlin}" if _nlin > 0 else f"Token #{self.pos}"
            self.errores.append(f"{_lstr}: falta operador entre operandos")
            self.en_cascada = True
            self.sincronizar("PYC", "FIN")  # Sincronizar hasta el ';' para no dañar lo que sigue
            if self.tipo_actual() == "PYC":
                self.pos += 1  # Consumir el ';'
            return {"tipo": "asignacion", "variable": nombre_var, "expresion": expr, "linea": _linea_asig}

        # CASO 3: Detectar falta de ';' cuando la siguiente sentencia empieza directo
        if self.tipo_actual() in ("LEER", "IMPRIMIR", "SI", "ID", "FIN"):
            _lstr = f"Línea {_linea_asig}" if _linea_asig > 0 else f"Token #{self.pos}"
            self.errores.append(f"{_lstr}: falta punto y coma ';'")
            self.en_cascada = True  
            return {"tipo": "asignacion", "variable": nombre_var, "expresion": expr, "linea": _linea_asig}

        self.consumir("PYC")
        return {"tipo": "asignacion", "variable": nombre_var, "expresion": expr, "linea": _linea_asig}
    
    def r_leer(self):
        _linea_leer = self.linea_actual()
        self.consumir("LEER")
        # Detectar parentesis al reves: leer)(x)
        if not self.en_cascada and self.tipo_actual() == "DPAREN":
            _nlin = self.linea_actual()
            _lstr = f"Línea {_nlin}" if _nlin > 0 else f"Token #{self.pos}"
            self.errores.append(f"{_lstr}: paréntesis en orden incorrecto, se esperaba '(' pero se encontró ')'")
            self.en_cascada = True
            self.pos += 1  # consumir el )
        self.consumir("IPAREN")
        tok_id = self.consumir("ID")
        nombre_var = self.lexema(tok_id[1]) if tok_id else "?"
        if tok_id and self.declarados and nombre_var not in self.declarados and not self.en_cascada:
            nlin = self.linea_token(tok_id[1])
            linea_str = f"Línea {nlin}" if nlin > 0 else f"Token #{self.pos - 1}"
            self.errores.append(f"{linea_str}: identificador '{nombre_var}' no declarado")
            self.no_declaradas.append(nombre_var)
            self.en_cascada = True
        self.consumir("DPAREN")
        self.consumir("PYC")
        return {"tipo": "leer", "variable": nombre_var, "linea": _linea_leer}

    def r_imprimir(self):
        _linea_imprimir = self.linea_actual()
        self.consumir("IMPRIMIR")
        # Detectar parentesis al reves: imprimir)(x)
        if not self.en_cascada and self.tipo_actual() == "DPAREN":
            _nlin = self.linea_actual()
            _lstr = f"Línea {_nlin}" if _nlin > 0 else f"Token #{self.pos}"
            self.errores.append(f"{_lstr}: paréntesis en orden incorrecto, se esperaba '(' pero se encontró ')'")
            self.en_cascada = True
            self.pos += 1  # consumir el )
        self.consumir("IPAREN")
        expr = self.r_expresion()
        self.consumir("DPAREN")
        self.consumir("PYC")
        return {"tipo": "imprimir", "expresion": expr, "linea": _linea_imprimir}

    def r_si(self):
        _linea_si = self.linea_actual()
        self.consumir("SI")
        self.consumir("IPAREN")
        cond = self.r_condicion()
        self.consumir("DPAREN")
        self.consumir("ENTONCES")
        rama_si = self.r_sentencias()
        rama_sino = []
        if self.tipo_actual() == "SINO":
            self.consumir("SINO")
            rama_sino = self.r_sentencias()
        self.consumir("FIN")
        return {"tipo": "si", "condicion": cond, "entonces": rama_si, "sino": rama_sino, "linea": _linea_si}

    def r_condicion(self):
        izq = self.r_expresion()
        op  = self.tipo_actual()
        if op in ("IGUAL", "MAYOR", "MENOR"):
            tok_op = self.token_actual(); self.pos += 1
            return {"tipo": "condicion", "hijos": [izq, tok_op[0], self.r_expresion()]}
        self.error(f"Operador relacional esperado pero encontró '{self.tipo_actual()}'")
        return {"tipo": "condicion", "hijos": [izq]}

    def r_expresion(self):
        hijos = [self.r_termino()]
        while self.tipo_actual() in ("MAS", "MENOS"):
            op = self.token_actual()[0]; self.pos += 1
            hijos += [op, self.r_termino()]
            
        # ─────────────────────────────────────────────────────────────────────
        #  ZONA DE DETECCIÓN DE ERRORES EN EXPRESIONES 
        # ─────────────────────────────────────────────────────────────────────
        if not self.en_cascada:
            # CASO A: Paréntesis de apertura huérfano/inesperado (ej: x = 7 + 8 * 9()
            if self.tipo_actual() == "IPAREN":
                _nlin = self.linea_actual()
                _lstr = f"Línea {_nlin}" if _nlin > 0 else f"Token #{self.pos}"
                self.errores.append(f"{_lstr}: paréntesis de apertura '(' huérfano o inesperado")
                self.pos += 1
                self.en_cascada = True
            
            # CASO B: Falta de operador clásico entre operandos (ej: x = 7 8)
            elif self.tipo_actual() in ("NUMERO", "ID", "BOOL", "CADENA"):
                _nlin = self.linea_actual()
                _lstr = f"Línea {_nlin}" if _nlin > 0 else f"Token #{self.pos}"
                self.errores.append(f"{_lstr}: falta operador entre operandos")
                self.pos += 1
                self.en_cascada = True

            # PÁNICO Y RECUPERACIÓN: Si caímos en un error, limpiamos la basura
            if self.en_cascada:
                parada = {"PYC", "FIN", "SINO", "EOF", "LEER", "IMPRIMIR", "SI", "ENTONCES", "DPAREN"}
                while self.tipo_actual() not in parada:
                    # Si nos topamos con el inicio de otra sentencia estructural, paramos en seco
                    if self.tipo_actual() in ("LEER", "IMPRIMIR", "SI", "FIN", "ID"):
                        break
                    self.pos += 1
                
                # ¡TRUCO CLAVE!: Apagamos la cascada aquí para que, al retornar a r_asignacion,
                # el parser tenga los ojos abiertos y pueda capturar si falta el ';' o si hay un ')'
                self.en_cascada = False

        return {"tipo": "expresion", "hijos": hijos}
    
    def r_termino(self):
        hijos = [self.r_factor()]
        while self.tipo_actual() in ("MUL", "DIV"):
            op = self.token_actual()[0]; self.pos += 1
            hijos += [op, self.r_factor()]
        return {"tipo": "termino", "hijos": hijos}

    def r_factor(self):
        tok = self.token_actual(); t = tok[0]
        if t == "NUMERO":
            self.pos += 1; hijo = {"tipo": "numero", "valor": self.lexema(tok[1]), "linea": -1}
        elif t == "ID":
            self.pos += 1
            nombre_id = self.lexema(tok[1])
            # Verificar si el ID fue declarado (solo aplica despues de INICIO)
            if self.declarados and nombre_id not in self.declarados and not self.en_cascada:
                nlin = self.linea_token(tok[1])
                linea_str = f"Línea {nlin}" if nlin > 0 else f"Token #{self.pos - 1}"
                self.errores.append(f"{linea_str}: identificador '{nombre_id}' no declarado")
                self.no_declaradas.append(nombre_id)
                self.en_cascada = True
            hijo = {"tipo": "id", "nombre": nombre_id, "linea": -1}
        elif t == "BOOL":
            self.pos += 1; hijo = {"tipo": "bool", "valor": self.lexema(tok[1]), "linea": -1}
        elif t == "CADENA":
            self.pos += 1; hijo = {"tipo": "cadena", "valor": self.lexema(tok[1]), "linea": -1}
        elif t == "IPAREN":
            self.consumir("IPAREN"); hijo = self.r_expresion(); self.consumir("DPAREN")
        else:
            self.error(f"Factor inválido: '{t}'"); self.pos += 1; return {"tipo": "error"}
        return {"tipo": "factor", "hijo": hijo}


# ─────────────────────────────────────────────────────────────────────────────
#  IMPRESIÓN DEL ÁRBOL
# ─────────────────────────────────────────────────────────────────────────────
# ─────────────────────────────────────────────────────────────────────────────
#  APLANAR — extrae la lista plana de tokens hoja de expr/term/factor/condicion
# ─────────────────────────────────────────────────────────────────────────────
def aplanar(nodo):
    """Devuelve lista de strings con los tokens hoja en orden izquierda→derecha."""
    if nodo is None:
        return []
    if isinstance(nodo, str):          # operador como "MAS", "MENOR", etc.
        simbolo = {"MAS":"+","MENOS":"-","MUL":"*","DIV":"/",
                   "IGUAL":"==","MAYOR":">","MENOR":"<"}.get(nodo, nodo)
        return [simbolo]
    if not isinstance(nodo, dict):
        return [str(nodo)]

    tipo = nodo.get("tipo","?")

    if tipo == "factor":
        return aplanar(nodo["hijo"])
    if tipo in ("expresion","termino"):
        resultado = []
        for h in nodo["hijos"]:
            resultado += aplanar(h)
        return resultado
    if tipo == "condicion":
        resultado = []
        for h in nodo["hijos"]:
            resultado += aplanar(h)
        return resultado
    if tipo == "numero":
        return [nodo["valor"]]
    if tipo == "id":
        return [nodo["nombre"]]
    if tipo == "bool":
        return [nodo["valor"]]
    if tipo == "cadena":
        return ['"' + nodo["valor"] + '"']
    if tipo == "error":
        return ["[ERROR]"]
    return []


def imprimir_arbol(nodo, prefix=None, is_last=True):
    BRANCH = "├── "; LAST = "└── "; PIPE = "│   "; SPACE = "    "
    is_root = prefix is None
    conn = "" if is_root else (LAST if is_last else BRANCH)
    cp   = "" if is_root else (prefix + (SPACE if is_last else PIPE))

    def linea(label): print((prefix or "") + conn + label)

    def imprimir_hojas(tokens_lista, base):
        """Imprime cada token hoja como hijo directo."""
        for i, tok in enumerate(tokens_lista):
            last = i == len(tokens_lista) - 1
            print(base + (LAST if last else BRANCH) + str(tok))

    def imprimir_sentencias(stmts, base):
        for i, s in enumerate(stmts):
            imprimir_arbol(s, base, i == len(stmts) - 1)

    if nodo is None: linea("None"); return
    tipo = nodo.get("tipo", "?")

    if tipo == "programa":
        linea(f"PROGRAMA  '{nodo['nombre']}'")
        decls = nodo.get("declaraciones", [])
        stmts = nodo.get("sentencias", [])
        # DECLARACIONES
        c1 = BRANCH if stmts else LAST
        e1 = PIPE   if stmts else SPACE
        print(cp + c1 + "DECLARACIONES")
        for i, d in enumerate(decls):
            last = i == len(decls) - 1
            etiqueta = f"var {d['nombre']} : {d['tipo_dato']}"
            if d.get("valor") is not None:
                etiqueta += f" = {d['valor']}"
            print(cp + e1 + (LAST if last else BRANCH) + etiqueta)
        # SENTENCIAS
        print(cp + LAST + "SENTENCIAS")
        imprimir_sentencias(stmts, cp + SPACE)

    elif tipo == "asignacion":
        hojas = [nodo["variable"], "="] + aplanar(nodo["expresion"])
        linea("ASIG")
        imprimir_hojas(hojas, cp)

    elif tipo == "leer":
        linea("LEER")
        print(cp + LAST + nodo["variable"])

    elif tipo == "imprimir":
        hojas = aplanar(nodo["expresion"])
        linea("IMPRIMIR")
        imprimir_hojas(hojas, cp)

    elif tipo == "si":
        linea("SI")
        cond_hojas = aplanar(nodo["condicion"])
        entonces   = nodo.get("entonces", [])
        sino       = nodo.get("sino", [])
        tiene_sino = bool(sino)

        # condicion
        c = BRANCH if entonces or tiene_sino else LAST
        e = PIPE   if entonces or tiene_sino else SPACE
        print(cp + c + "CONDICION")
        imprimir_hojas(cond_hojas, cp + e)

        # ENTONCES
        c2 = BRANCH if tiene_sino else LAST
        e2 = PIPE   if tiene_sino else SPACE
        print(cp + c2 + "ENTONCES")
        imprimir_sentencias(entonces, cp + e2)

        # SINO
        if tiene_sino:
            print(cp + LAST + "SINO")
            imprimir_sentencias(sino, cp + SPACE)

    elif tipo == "error":
        linea("[ERROR]")
    else:
        linea(str(nodo))


# ─────────────────────────────────────────────────────────────────────────────
#  MAIN
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    # ── Ejecutar el analizador lexico primero ─────────────────────────────
    import os
    import importlib.util
    _dir_actual = os.path.dirname(os.path.abspath(__file__))
    _ruta_lexico = os.path.join(_dir_actual, "..", "Lexico", "AnalizadorLexico.py")
    _spec = importlib.util.spec_from_file_location("AnalizadorLexico", _ruta_lexico)
    _lexico = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_lexico)
    _lexico.analizarArchivoFuente("progfte.txt")
    # ─────────────────────────────────────────────────────────────────────

    ARCHIVO_TOK = "progfte.tok"
    ARCHIVO_TAB = "progfte.tab"

    print("\n── Leyendo tokens y tabla de símbolos ──")
    tokens, mapa = leer_tokens(ARCHIVO_TOK, ARCHIVO_TAB)
    print(f"   {len(tokens)} tokens leídos")

    print("\n── Análisis sintáctico ──")
    parser = AnalizadorSintactico(tokens, mapa)
    arbol  = parser.parsear()

    if parser.errores:
        print(f"\n  ✗  {len(parser.errores)} error(es) sintáctico(s):\n")
        for e in parser.errores: print(f"     • {e}")

        # Guardar solo los errores en el .sin, sin árbol
        with open("progfte.sin", "w", encoding="utf-8") as f:
            f.write("ERRORES SINTÁCTICOS\n" + "=" * 50 + "\n")
            for e in parser.errores: f.write(f"• {e}\n")
        print("\n  No se genera árbol sintáctico debido a los errores.")
        print(f"  Errores guardados  →  progfte.sin")
    else:
        print("  ✓  Sin errores sintácticos")

        import io, sys
        buf = io.StringIO(); old = sys.stdout; sys.stdout = buf
        imprimir_arbol(arbol)
        sys.stdout = old
        arbol_txt = buf.getvalue()

        with open("progfte.sin", "w", encoding="utf-8") as f:
            f.write("ÁRBOL SINTÁCTICO\n" + "=" * 50 + "\n")
            f.write(arbol_txt)

        import json
        with open("progfte.ast.json", "w", encoding="utf-8") as f:
            json.dump(arbol, f, indent=4)

        print(f"\n── Árbol sintáctico ──\n{arbol_txt}")
        print("  Árbol guardado  →  progfte.sin")
        print("  AST guardado    →  progfte.ast.json")

    print(f"{'═'*55}\n")