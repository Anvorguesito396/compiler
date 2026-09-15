"""Semántico V3 enlazado al léxico V2 y sintáctico V2; conserva la semántica V2."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from Lexico.AnalizadorLexicoV2 import analizar_lexico, diagnostico, tabla_lexica
from Sintactico.AnalizadorSintacticoV2 import AnalizadorSintactico
from Semantico.SemV2.AnalizadorSemanticoV2 import (
    AnalizadorSemantico as BaseSemantica,
)

class AnalizadorSemantico(BaseSemantica):
    """Reutiliza verificaciones y pila de V2; añade ubicaciones exactas de V2."""
    def variable(self, nombre, nodo, padre=None, contexto='uso'):
        if isinstance(nodo, dict):
            nodo = nodo.get('ubicacion_variable') or nodo.get('ubicacion_valor') or nodo
        return super().variable(nombre, nodo, padre, contexto)

    def comparar_asignacion(self, nodo, nombre, destino, origen, padre=None):
        if isinstance(nodo, dict):
            nodo = nodo.get('ubicacion_valor') or nodo
        super().comparar_asignacion(nodo, nombre, destino, origen, padre)

    def _evaluar(self, nodo, padre=None):
        if not isinstance(nodo, dict) or nodo.get('tipo') not in self.OPERADORES:
            return super()._evaluar(nodo, padre)
        pos = self.ubicacion(nodo, padre)
        tipo, hijos = nodo['tipo'], nodo.get('hijos')
        valido = (isinstance(hijos, list) and bool(hijos) and len(hijos) % 2 == 1
                  and all(isinstance(h, dict) for h in hijos[::2])
                  and all(isinstance(h, str) and h in self.OPERADORES[tipo] for h in hijos[1::2])
                  and (tipo != 'condicion' or len(hijos) == 3))
        if not valido:
            # Conserva el diagnóstico de AST inválido de V2.
            return super()._evaluar(nodo, padre)
        self._evaluar(hijos[0], pos)
        posiciones = nodo.get('ubicaciones_operadores', [])
        for i in range(1, len(hijos), 2):
            self._evaluar(hijos[i + 1], pos)
            derecha, izquierda = self.pop(), self.pop()
            op = hijos[i]
            reducido = 'error'
            if 'error' not in (izquierda, derecha):
                if op in ('MAS', 'MENOS', 'MUL', 'DIV') and izquierda == derecha == 'ent':
                    reducido = 'ent'
                elif op in ('MAYOR', 'MENOR') and izquierda == derecha == 'ent':
                    reducido = 'bool'
                elif op == 'IGUAL' and izquierda == derecha:
                    reducido = 'bool'
                else:
                    indice = (i - 1) // 2
                    ubicacion = posiciones[indice] if indice < len(posiciones) else nodo
                    if op in ('MAS', 'MENOS', 'MUL', 'DIV'):
                        mensaje = 'Operación aritmética con tipos incompatibles (no enteros).'
                    else:
                        mensaje = f"Comparación con tipos incompatibles. No se puede aplicar '{op}' entre '{izquierda}' y '{derecha}'."
                    self.error(ubicacion, mensaje, pos)
            self.push(reducido)
        resultado = self.pop()
        nodo['tipo_inferido'] = resultado
        self.push(resultado)


def arbol_texto(ast):
    """Muestra los mismos nodos y tipos con las líneas de conexión de V1."""
    def preparar(nodo):
        if not isinstance(nodo, dict):
            return str(nodo), []
        etiqueta = nodo.get('tipo', 'declaracion')
        nombre = nodo.get('nombre', nodo.get('variable', nodo.get('valor', '')))
        tipo = f" [{nodo['tipo_inferido']}]" if 'tipo_inferido' in nodo else ''
        hijos = []
        for clave, valor in nodo.items():
            # Las ubicaciones siguen en el JSON; no se dibujan como nodos.
            if clave.startswith('ubicacion'):
                continue
            if isinstance(valor, (dict, list)):
                elementos = valor if isinstance(valor, list) else [valor]
                hijos.append((clave + ':', [preparar(h) for h in elementos]))
        return f'{etiqueta} {nombre}{tipo}', hijos

    lineas = []

    def dibujar(rama, prefijo='', ultimo=True, raiz=False):
        etiqueta, hijos = rama
        conector = '' if raiz else ('└── ' if ultimo else '├── ')
        lineas.append(prefijo + conector + etiqueta)
        siguiente = '' if raiz else prefijo + ('    ' if ultimo else '│   ')
        for i, hijo in enumerate(hijos):
            dibujar(hijo, siguiente, i == len(hijos) - 1)

    dibujar(preparar(ast), raiz=True)
    return '\n'.join(lineas)


def compilar(codigo):
    """Una llamada; cada fase recibe solo el resultado válido de la anterior."""
    tokens, errores = analizar_lexico(codigo)
    r = dict(exito=False, fase='léxico', errores=errores, ast=None,
             tokens=[asdict(t) for t in tokens], tabla_lexica=tabla_lexica(tokens),
             tabla_simbolos={}, traza_pila=[])
    if errores:
        return r
    parser = AnalizadorSintactico(tokens)
    ast = parser.parsear()
    r.update(fase='sintáctico', errores=parser.errores)
    if parser.errores:
        return r
    sem = AnalizadorSemantico()
    sem.analizar(ast)
    r.update(exito=not sem.errores, fase='semántico',
             errores=[dict(fase='semántico', **d) for d in sem.diagnosticos],
             ast=sem.ast, tabla_simbolos=sem.tabla_simbolos, traza_pila=sem.traza_pila)
    return r


def guardar_resultado(resultado, carpeta):
    """Sobrescribe todas las salidas propias incluso al fallar: no queda AST viejo."""
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    salidas = {'progfte.sem.v3.json': resultado,
               'progfte.ast.v2.json': resultado['ast'],
               'progfte.tok.v2.json': resultado['tokens'],
               'progfte.tab.v2.json': resultado['tabla_lexica']}
    for nombre, datos in salidas.items():
        (carpeta / nombre).write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding='utf-8')
    if resultado['exito']:
        texto = arbol_texto(resultado['ast'])
    else:
        texto = '\n'.join(formatear_diagnostico(e) for e in resultado['errores'])
    (carpeta / 'progfte.sem.v3').write_text(texto + '\n', encoding='utf-8')
    return texto


def formatear_diagnostico(error):
    """Presenta los errores con el estilo de V1 y conserva la columna de V3."""
    linea, columna, fase = error.get('linea'), error.get('columna'), error.get('fase')
    if linea is not None:
        ubicacion = f'Línea {linea}'
        if columna is not None:
            ubicacion += f', columna {columna}'
    else:
        ubicacion = 'Ubicación no disponible'
    etiqueta = {'semántico': 'Error semántico', 'sintáctico': 'Error sintáctico',
                'léxico': 'Error léxico', 'entrada': 'Error de entrada'}.get(fase, f'Error de {fase}')
    return f"{ubicacion}: {etiqueta}: {error['mensaje']}"


def main():
    # Permite imprimir las ramas también cuando Windows redirige la consola.
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--fuente', type=Path, default=Path(__file__).resolve().parents[2] / 'progfte2.txt')
    cli.add_argument('--salida', type=Path, default=Path(__file__).parent / 'output')
    args = cli.parse_args()
    try:
        resultado = compilar(args.fuente.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError) as e:
        resultado = dict(exito=False, fase='entrada', errores=[diagnostico('entrada', None, None, str(e))],
                         ast=None, tokens=[], tabla_lexica=[], tabla_simbolos={}, traza_pila=[])
    texto = guardar_resultado(resultado, args.salida)
    if resultado['exito']:
        print('\n  ✓  Sin errores semánticos.\n')
        print('── Árbol Semántico Anotado ──\n')
        print(texto)
    else:
        fase = resultado['fase']
        print(f"\n  ✗  {len(resultado['errores'])} error(es) {fase}(s):\n")
        for linea in texto.splitlines():
            print(f'     • {linea}')
        print('\n  No se genera árbol semántico anotado debido a los errores.')
    return int(not resultado['exito'])


if __name__ == '__main__':
    raise SystemExit(main())
