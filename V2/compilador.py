"""Compilador educativo V2. Las fases comparten datos, nunca salidas antiguas."""
from __future__ import annotations

import argparse
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class Error:
    fase: str
    linea: int
    columna: int
    mensaje: str

    def __str__(self):
        return f"{self.fase}: línea {self.linea}, columna {self.columna}: {self.mensaje}"


@dataclass
class Token:
    tipo: str
    texto: str
    linea: int
    columna: int


RESERVADAS = set("programa declarar inicio fin ent cad bool leer imprimir si entonces sino verdadero falso".split())
PATRON = re.compile(r'(?P<espacio>\s+)|(?P<comentario>/\*[\s\S]*?\*/)|(?P<cadena>"[^"\r\n]*")|(?P<numero>\d+)|(?P<id>[a-zA-Z][a-zA-Z0-9]*)|(?P<signo>==|[=+*/<>();,\-])')


def analizar_lexico(fuente):
    """Preserva la ubicación de cada ocurrencia, incluidos tokens repetidos."""
    tokens, errores = [], []
    pos, linea, columna = 0, 1, 1
    while pos < len(fuente):
        if fuente.startswith('/*', pos) and '*/' not in fuente[pos + 2:]:
            errores.append(Error('léxico', linea, columna, 'Comentario sin cierre.'))
            break
        m = PATRON.match(fuente, pos)
        if not m:
            errores.append(Error('léxico', linea, columna, f'Carácter o cadena inválida: {fuente[pos]!r}.'))
            texto = fuente[pos]
        else:
            texto, tipo = m.group(), m.lastgroup
            if tipo not in ('espacio', 'comentario'):
                if tipo == 'id' and texto in RESERVADAS:
                    tipo = texto
                elif tipo == 'signo':
                    tipo = texto
                tokens.append(Token(tipo, texto, linea, columna))
        saltos = texto.count('\n')
        columna = len(texto.rsplit('\n', 1)[-1]) + 1 if saltos else columna + len(texto)
        linea += saltos
        pos += len(texto)
    tokens.append(Token('EOF', '', linea, columna))
    return tokens, errores


class FalloSintactico(Exception):
    pass


class AnalizadorSintactico:
    """Descenso recursivo: comparación < suma < producto < factor."""
    def __init__(self, tokens):
        self.tokens, self.pos, self.errores = tokens, 0, []

    @property
    def actual(self):
        return self.tokens[self.pos]

    def tomar(self, tipo):
        t = self.actual
        if t.tipo != tipo:
            self.errores.append(Error('sintáctico', t.linea, t.columna,
                                      f'Se esperaba {tipo!r}; se encontró {t.texto or "fin de archivo"!r}.'))
            raise FalloSintactico()
        self.pos += 1
        return t

    def nodo(self, tipo, token, **campos):
        return dict(tipo=tipo, linea=token.linea, columna=token.columna, **campos)

    def parsear(self):
        try:
            t = self.tomar('programa')
            nombre = self.tomar('id').texto
            self.tomar('declarar')
            declaraciones = []
            while self.actual.tipo in ('ent', 'cad', 'bool'):
                tipo = self.actual.tipo
                self.tomar(tipo)
                while True:
                    var = self.tomar('id')
                    valor = None
                    if self.actual.tipo == '=':
                        self.tomar('=')
                        valor = self.expresion()
                    declaraciones.append(self.nodo('declaracion', var, nombre=var.texto,
                                                    tipo_dato=tipo, inicializador=valor))
                    if self.actual.tipo != ',':
                        break
                    self.tomar(',')
                self.tomar(';')
            self.tomar('inicio')
            sentencias = self.sentencias()
            self.tomar('fin')
            self.tomar('EOF')
            return self.nodo('programa', t, nombre=nombre, declaraciones=declaraciones, sentencias=sentencias)
        except FalloSintactico:
            return None

    def sentencias(self):
        resultado = []
        while self.actual.tipo not in ('fin', 'sino', 'EOF'):
            resultado.append(self.sentencia())
        return resultado

    def sentencia(self):
        t = self.actual
        if t.tipo == 'id':
            self.tomar('id')
            self.tomar('=')
            expr = self.expresion()
            self.tomar(';')
            return self.nodo('asignacion', t, variable=t.texto, expresion=expr)
        if t.tipo in ('leer', 'imprimir'):
            self.tomar(t.tipo)
            self.tomar('(')
            if t.tipo == 'leer':
                var = self.tomar('id')
                campos = dict(variable=var.texto, ubicacion_variable=dict(linea=var.linea, columna=var.columna))
            else:
                campos = dict(expresion=self.expresion())
            self.tomar(')')
            self.tomar(';')
            return self.nodo(t.tipo, t, **campos)
        if t.tipo == 'si':
            self.tomar('si')
            self.tomar('(')
            condicion = self.expresion()
            self.tomar(')')
            self.tomar('entonces')
            verdaderas = self.sentencias()
            falsas = []
            if self.actual.tipo == 'sino':
                self.tomar('sino')
                falsas = self.sentencias()
            self.tomar('fin')
            return self.nodo('si', t, condicion=condicion, entonces=verdaderas, sino=falsas)
        self.tomar('id')  # Diagnóstico uniforme de inicio de sentencia inválido.

    def expresion(self, nivel=0):
        niveles = (('==', '<', '>'), ('+', '-'), ('*', '/'))
        if nivel == len(niveles):
            return self.factor()
        izq = self.expresion(nivel + 1)
        while self.actual.tipo in niveles[nivel]:
            op = self.actual
            self.tomar(op.tipo)
            der = self.expresion(nivel + 1)
            izq = self.nodo('binaria', op, operador=op.tipo, izquierda=izq, derecha=der)
        return izq

    def factor(self):
        t = self.actual
        if t.tipo == '(':
            self.tomar('(')
            expr = self.expresion()
            self.tomar(')')
            return expr
        if t.tipo in ('numero', 'cadena', 'verdadero', 'falso', 'id'):
            self.tomar(t.tipo)
            if t.tipo == 'id':
                return self.nodo('id', t, nombre=t.texto)
            tipo = 'bool' if t.tipo in ('verdadero', 'falso') else t.tipo
            valor = t.texto[1:-1] if tipo == 'cadena' else t.texto
            return self.nodo(tipo, t, valor=valor)
        self.tomar('numero')


class AnalizadorSemantico:
    def __init__(self):
        self.tabla_simbolos = {}
        self.errores = []
        self.pila_semantica = []
        self.traza_pila = []

    def error(self, nodo, mensaje):
        nodo = nodo if isinstance(nodo, dict) else {}
        self.errores.append(Error('semántico', nodo.get('linea', 1), nodo.get('columna', 1), mensaje))

    def analizar(self, ast):
        # Cada invocación parte de un estado limpio.
        self.tabla_simbolos.clear()
        self.errores.clear()
        self.pila_semantica.clear()
        self.traza_pila.clear()
        # Ámbito global; los inicializadores solo ven declaraciones anteriores.
        for d in ast['declaraciones']:
            nombre, tipo = d['nombre'], d['tipo_dato']
            duplicada = nombre in self.tabla_simbolos
            if duplicada:
                self.error(d, f"Variable '{nombre}' declarada varias veces.")
            if d['inicializador'] is not None:
                obtenido = self.evaluar_expresion(d['inicializador'])
                self.compatible(d, nombre, tipo, obtenido)
            if not duplicada:
                self.tabla_simbolos[nombre] = tipo
            d['tipo_inferido'] = tipo
        self.sentencias(ast['sentencias'])
        return self.errores

    def variable(self, nombre, nodo):
        if nombre not in self.tabla_simbolos:
            self.error(nodo, f"Variable '{nombre}' no declarada.")
            return 'error'
        return self.tabla_simbolos[nombre]

    def compatible(self, nodo, nombre, esperado, obtenido):
        if 'error' not in (esperado, obtenido) and esperado != obtenido:
            self.error(nodo, f"Asignación incompatible a '{nombre}': se esperaba {esperado}, se obtuvo {obtenido}.")

    def sentencias(self, sentencias):
        for s in sentencias:
            tipo = s.get('tipo')
            if tipo == 'asignacion':
                destino = self.variable(s['variable'], s)
                resultado = self.evaluar_expresion(s['expresion'])
                self.compatible(s, s['variable'], destino, resultado)
                s['tipo_inferido'] = destino
            elif tipo == 'leer':
                s['tipo_inferido'] = self.variable(s['variable'], s.get('ubicacion_variable', s))
            elif tipo == 'imprimir':
                s['tipo_inferido'] = self.evaluar_expresion(s['expresion'])
            elif tipo == 'si':
                tipo_cond = self.evaluar_expresion(s['condicion'])
                if tipo_cond not in ('bool', 'error'):
                    self.error(s['condicion'], f'La condición debe ser bool, se obtuvo {tipo_cond}.')
                self.sentencias(s['entonces'])
                self.sentencias(s['sino'])
            else:
                self.error(s, f'Sentencia desconocida: {tipo!r}.')

    def evaluar_expresion(self, nodo):
        """Posorden: apila atributos, reduce operadores y devuelve un único tipo."""
        self._apilar(nodo)
        return self._pop()

    def _pop(self):
        tipo = self.pila_semantica.pop()
        self.traza_pila.append(dict(accion='desapilar', tipo=tipo, profundidad=len(self.pila_semantica)))
        return tipo

    def _apilar(self, nodo):
        tipo = 'error'
        if not isinstance(nodo, dict):
            self.error(nodo, 'Expresión ausente o malformada.')
        else:
            clase = nodo.get('tipo')
            if clase in ('numero', 'cadena', 'bool'):
                tipo = {'numero': 'ent', 'cadena': 'cad', 'bool': 'bool'}[clase]
            elif clase == 'id':
                tipo = self.variable(nodo.get('nombre'), nodo)
            elif clase == 'binaria':
                self._apilar(nodo.get('izquierda'))
                self._apilar(nodo.get('derecha'))
                der, izq = self._pop(), self._pop()
                op = nodo.get('operador')
                if 'error' not in (izq, der):
                    if op in ('+', '-', '*', '/') and izq == der == 'ent':
                        tipo = 'ent'
                    elif op in ('<', '>') and izq == der == 'ent':
                        tipo = 'bool'
                    elif op == '==' and izq == der:
                        tipo = 'bool'
                    else:
                        self.error(nodo, f'Operación incompatible: {izq} {op} {der}.')
            else:
                self.error(nodo, f'Expresión desconocida: {clase!r}.')
            nodo['tipo_inferido'] = tipo
        self.pila_semantica.append(tipo)
        self.traza_pila.append(dict(accion='apilar', tipo=tipo, profundidad=len(self.pila_semantica)))


def arbol_texto(ast):
    """Conserva jerarquía y anotaciones, incluidos operadores y ambas ramas."""
    lineas = []
    def visitar(nodo, prefijo=''):
        if not isinstance(nodo, dict):
            return
        nombre = nodo.get('nombre', nodo.get('variable', nodo.get('operador', nodo.get('valor', ''))))
        ti = f" [{nodo['tipo_inferido']}]" if 'tipo_inferido' in nodo else ''
        lineas.append(f"{prefijo}{nodo.get('tipo', '?')} {nombre}{ti}")
        for clave, valor in nodo.items():
            if isinstance(valor, list):
                lineas.append(f'{prefijo}  {clave}:')
                for hijo in valor:
                    visitar(hijo, prefijo + '    ')
            elif isinstance(valor, dict) and clave != 'ubicacion_variable':
                lineas.append(f'{prefijo}  {clave}:')
                visitar(valor, prefijo + '    ')
    visitar(ast)
    return '\n'.join(lineas)


def compilar(fuente):
    tokens, errores = analizar_lexico(fuente)
    resultado = dict(exito=False, fase='léxico', errores=errores, ast=None, tabla={}, traza_pila=[])
    if errores:
        return resultado
    parser = AnalizadorSintactico(tokens)
    ast = parser.parsear()
    resultado.update(fase='sintáctico', errores=parser.errores)
    if parser.errores:
        return resultado
    sem = AnalizadorSemantico()
    sem.analizar(ast)
    resultado.update(exito=not sem.errores, fase='semántico', errores=sem.errores,
                     ast=ast, tabla=sem.tabla_simbolos, traza_pila=sem.traza_pila)
    return resultado


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('fuente', type=Path, help='Archivo fuente, por ejemplo progfte.txt')
    parser.add_argument('--salida', type=Path, default=Path(__file__).parent / 'salida')
    args = parser.parse_args()
    try:
        fuente = args.fuente.read_text(encoding='utf-8-sig')
    except OSError as e:
        parser.exit(2, f'No se pudo leer el fuente: {e}\n')
    r = compilar(fuente)
    args.salida.mkdir(parents=True, exist_ok=True)
    # Siempre reemplaza ambas salidas, incluso si falla una fase temprana.
    datos = {**r, 'errores': [asdict(e) for e in r['errores']]}
    (args.salida / 'progfte.sem.json').write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding='utf-8')
    texto = '\n'.join(map(str, r['errores'])) if r['errores'] else arbol_texto(r['ast'])
    (args.salida / 'progfte.sem').write_text(texto + '\n', encoding='utf-8')
    print('Sin errores.' if r['exito'] else f"Se detectaron {len(r['errores'])} error(es) en fase {r['fase']}.")
    print(texto)
    return 0 if r['exito'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
