"""Sintáctico V2: gramática original, AST compatible y posiciones del léxico V2."""
import argparse
import json
from pathlib import Path
import sys

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from Lexico.AnalizadorLexicoV2 import analizar_lexico, diagnostico


class ErrorSintactico(Exception):
    pass


class AnalizadorSintactico:
    """No comprueba declaraciones ni tipos: esas reglas pertenecen al semántico."""
    INICIOS = {'ID', 'LEER', 'IMPRIMIR', 'SI'}

    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0
        self.errores = []

    @property
    def actual(self):
        return self.tokens[min(self.pos, len(self.tokens) - 1)]

    def error(self, mensaje):
        t = self.actual
        self.errores.append(diagnostico('sintáctico', t.linea, t.columna, mensaje))
        raise ErrorSintactico()

    def consumir(self, tipo):
        t = self.actual
        if t.tipo != tipo:
            self.error(f'Se esperaba {tipo}; se encontró {t.lexema or "fin de archivo"!r}.')
        self.pos += 1
        return t

    @staticmethod
    def ubicacion(t):
        return dict(linea=t.linea, columna=t.columna)

    def nodo(self, tipo, t, **campos):
        return dict(tipo=tipo, **self.ubicacion(t), **campos)

    def parsear(self):
        self.pos = 0
        self.errores.clear()
        try:
            ast = self.r_programa()
            self.consumir('EOF')
        except ErrorSintactico:
            return None
        return None if self.errores else ast

    def r_programa(self):
        t = self.consumir('PROGRAMA')
        nombre = self.consumir('ID').lexema
        self.consumir('DECLARAR')
        declaraciones = []
        while self.actual.tipo == 'TIPO':
            try:
                declaraciones.extend(self.r_declaracion())
            except ErrorSintactico:
                while self.actual.tipo not in {'PYC', 'TIPO', 'INICIO', 'EOF'}:
                    self.pos += 1
                if self.actual.tipo == 'PYC':
                    self.pos += 1
        self.consumir('INICIO')
        sentencias = self.r_sentencias()
        self.consumir('FIN')
        return self.nodo('programa', t, nombre=nombre, declaraciones=declaraciones, sentencias=sentencias)

    def r_declaracion(self):
        tipo = self.consumir('TIPO').lexema
        declaraciones = []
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
                while self.actual.tipo not in self.INICIOS | {'PYC', 'FIN', 'SINO', 'EOF'}:
                    self.pos += 1
                if self.actual.tipo == 'PYC':
                    self.pos += 1
        return sentencias

    def r_sentencia(self):
        t = self.actual
        if t.tipo == 'ID':
            self.consumir('ID')
            self.consumir('ASIG')
            expresion = self.r_expresion()
            self.consumir('PYC')
            return self.nodo('asignacion', t, variable=t.lexema, expresion=expresion)
        if t.tipo == 'LEER':
            self.consumir('LEER')
            self.consumir('IPAREN')
            v = self.consumir('ID')
            self.consumir('DPAREN')
            self.consumir('PYC')
            return self.nodo('leer', t, variable=v.lexema, ubicacion_variable=self.ubicacion(v))
        if t.tipo == 'IMPRIMIR':
            self.consumir('IMPRIMIR')
            self.consumir('IPAREN')
            expresion = self.r_expresion()
            self.consumir('DPAREN')
            self.consumir('PYC')
            return self.nodo('imprimir', t, expresion=expresion)
        if t.tipo == 'SI':
            self.consumir('SI')
            self.consumir('IPAREN')
            condicion = self.r_condicion()
            self.consumir('DPAREN')
            self.consumir('ENTONCES')
            verdaderas = self.r_sentencias()
            falsas = []
            if self.actual.tipo == 'SINO':
                self.consumir('SINO')
                falsas = self.r_sentencias()
            self.consumir('FIN')
            return self.nodo('si', t, condicion=condicion, entonces=verdaderas, sino=falsas)
        self.error(f'Inicio de sentencia inválido: {t.lexema!r}.')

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
        return self.r_secuencia('expresion', {'MAS', 'MENOS'}, self.r_termino)

    def r_termino(self):
        return self.r_secuencia('termino', {'MUL', 'DIV'}, self.r_factor)

    def r_secuencia(self, tipo, operadores, siguiente):
        t = self.actual
        hijos, posiciones = [siguiente()], []
        while self.actual.tipo in operadores:
            op = self.actual
            self.pos += 1
            hijos.extend([op.tipo, siguiente()])
            posiciones.append(self.ubicacion(op))
        return self.nodo(tipo, t, hijos=hijos, ubicaciones_operadores=posiciones)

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


def analizar_fuente(codigo):
    tokens, errores = analizar_lexico(codigo)
    if errores:
        return dict(exito=False, fase='léxico', ast=None, errores=errores)
    parser = AnalizadorSintactico(tokens)
    ast = parser.parsear()
    return dict(exito=not parser.errores, fase='sintáctico', ast=ast, errores=parser.errores)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('fuente', type=Path)
    cli.add_argument('--salida', type=Path, default=Path(__file__).parent / 'salida_v2')
    args = cli.parse_args()
    try:
        resultado = analizar_fuente(args.fuente.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError) as e:
        resultado = dict(exito=False, fase='entrada', ast=None, errores=[diagnostico('entrada', None, None, str(e))])
    args.salida.mkdir(parents=True, exist_ok=True)
    (args.salida / 'progfte.sin.v2.json').write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f"Fase {resultado['fase']}: {len(resultado['errores'])} error(es).")
    for e in resultado['errores']:
        print(e)
    return int(not resultado['exito'])


if __name__ == '__main__':
    raise SystemExit(main())
