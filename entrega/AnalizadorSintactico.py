"""Sintáctico V2: organización de V1, AST compatible y posiciones por token.

Se conservan las reglas separadas y la impresión del árbol de V1. Los errores
se registran antes de sincronizar; nunca se entrega un AST parcial al semántico.
"""
import argparse
import json
from pathlib import Path
import sys

if __package__ in (None, ''):
    from AnalizadorLexico import analizar_lexico, diagnostico
else:
    from .AnalizadorLexico import analizar_lexico, diagnostico


class ErrorSintactico(Exception):
    pass


class AnalizadorSintactico:
    """
    programa      → PROGRAMA ID DECLARAR declaraciones INICIO sentencias FIN
    declaraciones → (TIPO ID (ASIG valor)? (COMA ID (ASIG valor)?)* PYC)*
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
    INICIOS = {'ID', 'LEER', 'IMPRIMIR', 'SI'}

    def __init__(self, tokens):
        # Inicializa el analizador sintáctico con la lista de tokens generada por el analizador léxico
        self.tokens = tokens
        # Posición del token actual que se está analizando
        self.pos = 0
        # Lista para ir guardando los errores sintácticos que se encuentren
        self.errores = []

    # Las posiciones pertenecen a cada aparición, no al código del lexema.
    def token_actual(self):
        return self.actual

    def tipo_actual(self):
        return self.actual.tipo

    def linea_actual(self):
        return self.actual.linea

    def sincronizar(self, *tipos):
        # Función para recuperación de errores: avanza tokens (los ignora) hasta encontrar un token seguro
        # Tokens que inician sentencias nuevas — nunca consumirlos al sincronizar
        while self.tipo_actual() not in set(tipos) | {'EOF'}:
            self.pos += 1

    @property
    def actual(self):
        # Obtiene el token actual asegurando que no se pase del límite de la lista de tokens
        return self.tokens[min(self.pos, len(self.tokens) - 1)]

    def error(self, mensaje):
        # Registra un error sintáctico usando la ubicación del token actual y lanza una excepción
        t = self.actual
        self.errores.append(diagnostico('sintáctico', t.linea, t.columna, mensaje))
        raise ErrorSintactico()

    def consumir(self, tipo):
        # Verifica si el token actual es del tipo esperado. Si lo es, avanza; si no, lanza un error.
        t = self.actual
        if t.tipo != tipo:
            # Diccionario con mensajes de error amigables y específicos según lo que faltó
            MENSAJES = {
                "IPAREN": "falta paréntesis de apertura '('",
                "DPAREN": "falta paréntesis de cierre ')'",
                "PYC": "falta punto y coma ';'",
                "ASIG": "falta operador de asignación '='",
                "ENTONCES": "falta palabra reservada 'entonces'",
                "INICIO": "falta palabra reservada 'inicio'",
                "FIN": "falta palabra reservada 'fin'",
                "DECLARAR": "falta palabra reservada 'declarar'",
                "ID": f"se esperaba un identificador pero se encontró '{t.lexema}'",
            }
            self.error(MENSAJES.get(tipo,
                f'Se esperaba {tipo}; se encontró {t.lexema or "fin de archivo"!r}.'))
        # Avanza al siguiente token
        self.pos += 1
        return t

    @staticmethod
    def ubicacion(t):
        return dict(linea=t.linea, columna=t.columna)

    def nodo(self, tipo, t, **campos):
        return dict(tipo=tipo, **self.ubicacion(t), **campos)

    def parsear(self):
        # Punto de entrada para iniciar el análisis sintáctico
        self.pos = 0
        self.errores.clear()
        try:
            # Comienza analizando la regla raíz 'programa'
            ast = self.r_programa()
            # Al finalizar, asegura que se consuma el fin de archivo (EOF)
            self.consumir('EOF')
        except ErrorSintactico:
            # Si hay un error sintáctico irrecuperable en el nivel más alto, retorna None
            return None
        # Retorna el AST construido si no hubo errores, de lo contrario None
        return None if self.errores else ast

    def r_programa(self):
        # Analiza la estructura principal: PROGRAMA id DECLARAR ... INICIO ... FIN
        t = self.consumir('PROGRAMA')
        nombre = self.consumir('ID').lexema
        self.consumir('DECLARAR')
        # Analiza el bloque de declaraciones
        declaraciones = self.r_declaraciones()
        self.consumir('INICIO')
        # Analiza el bloque de sentencias (código ejecutable)
        sentencias = self.r_sentencias()
        self.consumir('FIN')
        # Crea y devuelve el nodo raíz 'programa' con sus ramas
        return self.nodo('programa', t, nombre=nombre, declaraciones=declaraciones, sentencias=sentencias)

    def r_declaraciones(self):
        declaraciones = []
        while self.actual.tipo == 'TIPO':
            try:
                declaraciones.extend(self.r_declaracion())
            except ErrorSintactico:
                while self.actual.tipo not in {'PYC', 'TIPO', 'INICIO', 'EOF'}:
                    self.pos += 1
                if self.actual.tipo == 'PYC':
                    self.pos += 1
        return declaraciones

    def r_declaracion(self):
        tipo = self.consumir('TIPO').lexema
        declaraciones = []
        # Primera variable obligatoria + opcional inicializacion
        while True:
            t = self.consumir('ID')
            valor, pos_valor = None, None
            if self.actual.tipo == 'ASIG':
                self.consumir('ASIG')
                v = self.actual
                if v.tipo not in {'NUMERO', 'CADENA', 'BOOL', 'ID'}:
                    self.error('Inicializador inválido: se esperaba un literal o identificador.')
                self.pos += 1
                valor, pos_valor = v.lexema, self.ubicacion(v)
            declaraciones.append(dict(nombre=t.lexema, tipo_dato=tipo, valor=valor,
                                      **self.ubicacion(t), ubicacion_valor=pos_valor))
            # Variables adicionales: (COMA ID (ASIG valor)?)*
            if self.actual.tipo != 'COMA':
                break
            self.consumir('COMA')
        self.consumir('PYC')
        return declaraciones

    def r_sentencias(self):
        sentencias = []
        while self.actual.tipo not in {'FIN', 'SINO', 'EOF'}:
            inicio = self.pos
            try:
                sentencias.append(self.r_sentencia())
            except ErrorSintactico:
                # Recuperación acotada: conservar la siguiente sentencia reconocible.
                if self.pos == inicio:
                    self.pos += 1
                self.sincronizar(*(self.INICIOS | {'PYC', 'FIN', 'SINO', 'EOF'}))
                if self.actual.tipo == 'PYC':
                    self.pos += 1
        return sentencias

    def r_sentencia(self):
        t = self.tipo_actual()
        if t == "ID":       return self.r_asignacion()
        if t == "LEER":     return self.r_leer()
        if t == "IMPRIMIR": return self.r_imprimir()
        if t == "SI":       return self.r_si()
        self.error(f"Sentencia inesperada: '{self.actual.lexema}'")

    def r_asignacion(self):
        tok_id = self.consumir('ID')
        nombre_var = tok_id.lexema
        # Las variables no declaradas se comprueban durante el análisis semántico.
        self.consumir('ASIG')
        expr = self.r_expresion()

        # ─────────────────────────────────────────────────────────────────────
        #  ZONA DE AUDITORÍA DE CIERRE DE SENTENCIA (Tu red de seguridad)
        # ─────────────────────────────────────────────────────────────────────
        # CASO 1: Detectar paréntesis de cierre huérfano al final: x = 7 + 8 * 9);
        if self.tipo_actual() == 'DPAREN':
            self.error("paréntesis de cierre ')' sin apertura '('")
        # CASO 2: Los operandos huérfanos se reportan en r_expresion.
        # CASO 3: Detectar falta de ';' cuando la siguiente sentencia empieza directo
        self.consumir('PYC')
        return self.nodo('asignacion', tok_id, variable=nombre_var, expresion=expr)

    def r_leer(self):
        tok_leer = self.consumir('LEER')
        # Detectar parentesis al reves: leer)(x)
        if self.tipo_actual() == 'DPAREN':
            self.error("paréntesis en orden incorrecto, se esperaba '(' pero se encontró ')'")
        self.consumir('IPAREN')
        tok_id = self.consumir('ID')
        self.consumir('DPAREN')
        self.consumir('PYC')
        return self.nodo('leer', tok_leer, variable=tok_id.lexema,
                         ubicacion_variable=self.ubicacion(tok_id))

    def r_imprimir(self):
        tok_imprimir = self.consumir('IMPRIMIR')
        # Detectar parentesis al reves: imprimir)(x)
        if self.tipo_actual() == 'DPAREN':
            self.error("paréntesis en orden incorrecto, se esperaba '(' pero se encontró ')'")
        self.consumir('IPAREN')
        expr = self.r_expresion()
        self.consumir('DPAREN')
        self.consumir('PYC')
        return self.nodo('imprimir', tok_imprimir, expresion=expr)

    def r_si(self):
        tok_si = self.consumir('SI')
        self.consumir('IPAREN')
        cond = self.r_condicion()
        self.consumir('DPAREN')
        self.consumir('ENTONCES')
        rama_si = self.r_sentencias()
        rama_sino = []
        if self.tipo_actual() == 'SINO':
            self.consumir('SINO')
            rama_sino = self.r_sentencias()
        self.consumir('FIN')
        return self.nodo('si', tok_si, condicion=cond, entonces=rama_si, sino=rama_sino)

    def r_condicion(self):
        t = self.actual
        izquierda = self.r_expresion()
        op = self.actual
        if op.tipo not in {'IGUAL', 'MAYOR', 'MENOR'}:
            self.error('La condición requiere ==, > o < entre dos expresiones.')
        self.pos += 1
        derecha = self.r_expresion()
        return self.nodo('condicion', t, hijos=[izquierda, op.tipo, derecha],
                         ubicaciones_operadores=[self.ubicacion(op)])

    def r_expresion(self):
        tok_inicio = self.token_actual()
        hijos = [self.r_termino()]
        posiciones = []
        while self.tipo_actual() in ('MAS', 'MENOS'):
            tok_op = self.token_actual()
            self.pos += 1
            posiciones.append(self.ubicacion(tok_op))
            hijos += [tok_op.tipo, self.r_termino()]

        # ─────────────────────────────────────────────────────────────────────
        #  ZONA DE DETECCIÓN DE ERRORES EN EXPRESIONES
        # ─────────────────────────────────────────────────────────────────────
        # CASO A: Paréntesis de apertura huérfano/inesperado (ej: x = 7 + 8 * 9()
        if self.tipo_actual() == 'IPAREN':
            self.error("paréntesis de apertura '(' huérfano o inesperado")
        # CASO B: Falta de operador clásico entre operandos (ej: x = 7 8)
        if self.tipo_actual() in ('NUMERO', 'ID', 'BOOL', 'CADENA'):
            self.error('falta operador entre operandos')
        # PÁNICO Y RECUPERACIÓN: r_sentencias registra el fallo y sincroniza.
        return self.nodo('expresion', tok_inicio, hijos=hijos,
                         ubicaciones_operadores=posiciones)

    def r_termino(self):
        tok_inicio = self.token_actual()
        hijos = [self.r_factor()]
        posiciones = []
        while self.tipo_actual() in ('MUL', 'DIV'):
            tok_op = self.token_actual()
            self.pos += 1
            posiciones.append(self.ubicacion(tok_op))
            hijos += [tok_op.tipo, self.r_factor()]
        return self.nodo('termino', tok_inicio, hijos=hijos,
                         ubicaciones_operadores=posiciones)

    def r_factor(self):
        t = self.actual
        if t.tipo == 'IPAREN':
            self.pos += 1
            hijo = self.r_expresion()
            self.consumir('DPAREN')
        elif t.tipo == 'ID':
            self.pos += 1
            hijo = self.nodo('id', t, nombre=t.lexema)
        elif t.tipo in {'NUMERO', 'CADENA', 'BOOL'}:
            self.pos += 1
            hijo = self.nodo({'NUMERO':'numero', 'CADENA':'cadena', 'BOOL':'bool'}[t.tipo], t, valor=t.lexema)
        else:
            self.error(f'Factor inválido: {t.lexema or "fin de archivo"!r}.')
        return self.nodo('factor', t, hijo=hijo)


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




def analizar_fuente(codigo):
    tokens, errores = analizar_lexico(codigo)
    if errores:
        return dict(exito=False, fase='léxico', ast=None, errores=errores)
    parser = AnalizadorSintactico(tokens)
    ast = parser.parsear()
    return dict(exito=not parser.errores, fase='sintáctico', ast=ast, errores=parser.errores)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('fuente', type=Path, nargs='?', default=Path('progfte2.txt'))
    cli.add_argument('--salida', type=Path, default=Path(__file__).parent / 'output')
    args = cli.parse_args()
    if not args.fuente.is_absolute():
        args.fuente = Path(__file__).resolve().parent.parent / args.fuente
    try:
        resultado = analizar_fuente(args.fuente.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError) as e:
        resultado = dict(exito=False, fase='entrada', ast=None, errores=[diagnostico('entrada', None, None, str(e))])
    args.salida.mkdir(parents=True, exist_ok=True)
    (args.salida / 'progfte.sin.json').write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f"Fase {resultado['fase']}: {len(resultado['errores'])} error(es).")
    for e in resultado['errores']:
        print(e)
    return int(not resultado['exito'])


if __name__ == '__main__':
    raise SystemExit(main())
