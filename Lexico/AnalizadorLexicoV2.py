"""Léxico V2: mismos lexemas, ubicaciones por ocurrencia y errores estructurados."""
import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re


RESERVADAS = {
    'programa': 'PROGRAMA', 'inicio': 'INICIO', 'declarar': 'DECLARAR',
    'fin': 'FIN', 'ent': 'TIPO', 'cad': 'TIPO', 'bool': 'TIPO',
    'leer': 'LEER', 'imprimir': 'IMPRIMIR', 'si': 'SI',
    'entonces': 'ENTONCES', 'sino': 'SINO', 'verdadero': 'BOOL', 'falso': 'BOOL',
}
SIGNOS = {'==': 'IGUAL', '=': 'ASIG', '+': 'MAS', '-': 'MENOS', '*': 'MUL',
          '/': 'DIV', '>': 'MAYOR', '<': 'MENOR', '(': 'IPAREN', ')': 'DPAREN',
          ';': 'PYC', ',': 'COMA'}
PALABRA = re.compile(r'[a-zA-Z][a-zA-Z0-9]*')
NUMERO = re.compile(r'[0-9]+')


@dataclass(frozen=True)
class Token:
    tipo: str
    lexema: str
    linea: int
    columna: int


def diagnostico(fase, linea, columna, mensaje):
    return dict(fase=fase, linea=linea, columna=columna, mensaje=mensaje)


def analizar_lexico(codigo):
    """Escanea el texto original; no elimina comentarios antes de contar líneas.

    Las columnas cuentan caracteres (una tabulación cuenta como uno), base 1.
    No imprime ni escribe: cada llamada devuelve tokens y errores independientes.
    """
    codigo = codigo.removeprefix('\ufeff').replace('\r\n', '\n').replace('\r', '\n')
    tokens, errores = [], []
    pos, linea, columna = 0, 1, 1

    def avanzar(texto):
        nonlocal pos, linea, columna
        pos += len(texto)
        saltos = texto.count('\n')
        linea += saltos
        columna = len(texto.rsplit('\n', 1)[-1]) + 1 if saltos else columna + len(texto)

    while pos < len(codigo):
        c = codigo[pos]
        if c.isspace():
            avanzar(c)
            continue
        if codigo.startswith('/*', pos):
            cierre = codigo.find('*/', pos + 2)
            if cierre < 0:
                errores.append(diagnostico('léxico', linea, columna, 'Comentario sin cierre */.'))
                avanzar(codigo[pos:])
            else:
                avanzar(codigo[pos:cierre + 2])
            continue
        if c == '"':
            cierre = codigo.find('"', pos + 1)
            salto = codigo.find('\n', pos + 1)
            if cierre < 0 or (salto >= 0 and salto < cierre):
                errores.append(diagnostico('léxico', linea, columna, 'Cadena sin comillas de cierre en la misma línea.'))
                avanzar(codigo[pos:salto] if salto >= 0 else codigo[pos:])
            else:
                texto = codigo[pos:cierre + 1]
                tokens.append(Token('CADENA', texto, linea, columna))
                avanzar(texto)
            continue
        m = PALABRA.match(codigo, pos) or NUMERO.match(codigo, pos)
        if m:
            texto = m.group()
            fin = m.end()
            # No convertir un identificador mal escrito en varios tokens válidos.
            while fin < len(codigo) and not codigo[fin].isspace() and codigo[fin] not in '=+-*/><();,"':
                fin += 1
            if fin != m.end():
                texto = codigo[pos:fin]
                errores.append(diagnostico('léxico', linea, columna, f'Identificador o número inválido: {texto!r}.'))
            else:
                tipo = 'NUMERO' if texto[0].isdigit() else RESERVADAS.get(texto, 'ID')
                tokens.append(Token(tipo, texto, linea, columna))
            avanzar(texto)
            continue
        texto = '==' if codigo.startswith('==', pos) else c
        if texto in SIGNOS:
            tokens.append(Token(SIGNOS[texto], texto, linea, columna))
        else:
            errores.append(diagnostico('léxico', linea, columna, f'Carácter inválido: {texto!r}.'))
        avanzar(texto)
    tokens.append(Token('EOF', '', linea, columna))
    return tokens, errores


def tabla_lexica(tokens):
    """Tabla informativa de lexemas únicos. El parser usa los tokens completos."""
    tabla = {}
    for t in tokens:
        if t.tipo != 'EOF':
            tabla.setdefault(t.lexema, dict(tipo=t.tipo, lexema=t.lexema, ocurrencias=[]))['ocurrencias'].append(
                dict(linea=t.linea, columna=t.columna))
    return list(tabla.values())


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('fuente', type=Path)
    cli.add_argument('--salida', type=Path, default=Path(__file__).parent / 'salida_v2')
    args = cli.parse_args()
    try:
        tokens, errores = analizar_lexico(args.fuente.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError) as e:
        tokens, errores = [], [diagnostico('entrada', None, None, str(e))]
    args.salida.mkdir(parents=True, exist_ok=True)
    datos = dict(exito=not errores, tokens=[asdict(t) for t in tokens], tabla=tabla_lexica(tokens), errores=errores)
    (args.salida / 'progfte.lex.v2.json').write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'Tokens: {len(tokens)}; errores: {len(errores)}.')
    for e in errores:
        print(e)
    return int(bool(errores))


if __name__ == '__main__':
    raise SystemExit(main())
