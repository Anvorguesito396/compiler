"""Semántico V2 compatible con el AST del sintáctico original, sin reemplazarlo."""
import argparse
import copy
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


class AnalizadorSemantico:
    TIPOS = {'ent', 'cad', 'bool'}
    OPERADORES = {'expresion': {'MAS', 'MENOS'}, 'termino': {'MUL', 'DIV'},
                  'condicion': {'IGUAL', 'MAYOR', 'MENOR'}}

    def __init__(self, ast_file=None):
        self.ast_file = ast_file
        self.ast = None
        self.tabla_simbolos = {}
        self.errores = []
        self.diagnosticos = []
        self.pila_semantica = []
        self.traza_pila = []

    @staticmethod
    def ubicacion(nodo, padre=None):
        # El AST original no contiene columnas: nunca se inventa una posición.
        nodo = nodo if isinstance(nodo, dict) else {}
        padre = padre or {}
        return {k: nodo[k] if isinstance(nodo.get(k), int) and nodo[k] > 0 else padre.get(k)
                for k in ('linea', 'columna')}

    def error(self, nodo, mensaje, padre=None):
        pos = self.ubicacion(nodo, padre)
        prefijo = f"Línea {pos['linea']}" if pos['linea'] else 'Ubicación no disponible'
        if pos['columna']:
            prefijo += f", columna {pos['columna']}"
        self.errores.append(f'{prefijo}: Error semántico: {mensaje}')
        self.diagnosticos.append(dict(**pos, mensaje=mensaje))

    def cargar_ast(self):
        self.ast = json.loads(Path(self.ast_file).read_text(encoding='utf-8-sig'))

    def analizar(self, ast=None):
        self.errores.clear()
        self.diagnosticos.clear()
        self.tabla_simbolos.clear()
        self.pila_semantica.clear()
        self.traza_pila.clear()
        if ast is not None:
            self.ast = copy.deepcopy(ast)
        elif self.ast_file is not None:
            self.cargar_ast()
        if not isinstance(self.ast, dict) or self.ast.get('tipo') != 'programa':
            self.error(self.ast, 'El árbol sintáctico del programa es inválido.')
            return self.errores
        self.construir_tabla_simbolos()
        self.analizar_sentencias(self.ast.get('sentencias'), self.ubicacion(self.ast))
        return self.errores

    def construir_tabla_simbolos(self):
        declaraciones = self.ast.get('declaraciones')
        if not isinstance(declaraciones, list):
            self.error(self.ast, 'La lista de declaraciones del árbol sintáctico es inválida.')
            return
        # Ámbito global como en el original. Primero registrar todos los nombres.
        for d in declaraciones:
            if not isinstance(d, dict) or not isinstance(d.get('nombre'), str) or d.get('tipo_dato') not in self.TIPOS:
                self.error(d, 'Se encontró una declaración inválida en el árbol sintáctico.')
                continue
            nombre = d['nombre']
            if nombre in self.tabla_simbolos:
                self.error(d, f"Variable '{nombre}' declarada múltiple veces.")
            else:
                self.tabla_simbolos[nombre] = d['tipo_dato']
            d['tipo_inferido'] = d['tipo_dato']
        for d in declaraciones:
            if not isinstance(d, dict) or d.get('tipo_dato') not in self.TIPOS:
                continue
            valor = d.get('valor')
            if valor is None:
                continue
            # El sintáctico guarda un lexema simple, no un árbol inicializador.
            if isinstance(valor, str) and re.fullmatch(r'\d+', valor):
                tipo = 'ent'
            elif isinstance(valor, str) and re.fullmatch(r'"[^"\r\n]*"', valor):
                tipo = 'cad'
            elif valor in ('verdadero', 'falso'):
                tipo = 'bool'
            elif isinstance(valor, str) and re.fullmatch(r'[a-zA-Z][a-zA-Z0-9]*', valor):
                tipo = self.variable(valor, d, contexto='inicializacion')
            else:
                self.error(d, 'El valor de inicialización es inválido.')
                tipo = 'error'
            d['tipo_inicializador'] = tipo
            self.comparar_asignacion(d, d.get('nombre'), d['tipo_dato'], tipo)

    def variable(self, nombre, nodo, padre=None, contexto='uso'):
        if isinstance(nombre, str) and nombre in self.tabla_simbolos:
            return self.tabla_simbolos[nombre]
        if contexto == 'lectura':
            mensaje = f"Variable '{nombre}' no declarada en lectura."
        elif contexto == 'asignacion':
            mensaje = f"Variable '{nombre}' no declarada."
        elif contexto == 'inicializacion':
            mensaje = f"Uso de variable '{nombre}' no declarada en inicialización."
        else:
            mensaje = f"Uso de variable '{nombre}' no declarada."
        self.error(nodo, mensaje, padre)
        return 'error'

    def comparar_asignacion(self, nodo, nombre, destino, origen, padre=None):
        if 'error' not in (destino, origen) and destino != origen:
            self.error(nodo, f"Incompatibilidad de tipos en asignación a '{nombre}'. No se puede asignar '{origen}' a una variable de tipo '{destino}'.", padre)

    def analizar_sentencias(self, sentencias, padre=None):
        if not isinstance(sentencias, list):
            self.error(None, 'La lista de sentencias del árbol sintáctico es inválida.', padre)
            return
        for s in sentencias:
            if not isinstance(s, dict):
                self.error(s, 'Se encontró una sentencia inválida en el árbol sintáctico.', padre)
                continue
            pos = self.ubicacion(s, padre)
            tipo = s.get('tipo')
            if tipo == 'asignacion':
                destino = self.variable(s.get('variable'), s, pos, contexto='asignacion')
                origen, _ = self.evaluar_expresion(s.get('expresion'), pos)
                self.comparar_asignacion(s, s.get('variable'), destino, origen, pos)
                s['tipo_inferido'] = destino
            elif tipo == 'leer':
                s['tipo_inferido'] = self.variable(s.get('variable'), s, pos, contexto='lectura')
            elif tipo == 'imprimir':
                s['tipo_inferido'], _ = self.evaluar_expresion(s.get('expresion'), pos)
            elif tipo == 'si':
                cond, _ = self.evaluar_expresion(s.get('condicion'), pos)
                if cond not in ('bool', 'error'):
                    self.error(s, f"La condición del 'si' debe ser booleana, se encontró '{cond}'.", pos)
                self.analizar_sentencias(s.get('entonces'), pos)
                self.analizar_sentencias(s.get('sino', []), pos)
            else:
                self.error(s, f"Tipo de sentencia desconocido en el árbol sintáctico: '{tipo}'.", pos)

    def push(self, tipo):
        self.pila_semantica.append(tipo)
        self.traza_pila.append(dict(accion='apilar', tipo=tipo, profundidad=len(self.pila_semantica)))

    def pop(self):
        tipo = self.pila_semantica.pop()
        self.traza_pila.append(dict(accion='desapilar', tipo=tipo, profundidad=len(self.pila_semantica)))
        return tipo

    def evaluar_expresion(self, nodo, padre=None):
        self._evaluar(nodo, padre)
        return self.pop(), self.ubicacion(nodo, padre)['linea']

    def _evaluar(self, nodo, padre=None):
        """Posorden sobre expresion/termino/factor/hijos del AST original."""
        pos = self.ubicacion(nodo, padre)
        resultado = 'error'
        if not isinstance(nodo, dict):
            self.error(nodo, 'La expresión está ausente o tiene una estructura inválida.', pos)
        else:
            tipo = nodo.get('tipo')
            if tipo in ('numero', 'cadena', 'bool'):
                resultado = {'numero': 'ent', 'cadena': 'cad', 'bool': 'bool'}[tipo]
            elif tipo == 'id':
                resultado = self.variable(nodo.get('nombre'), nodo, pos, contexto='uso')
            elif tipo == 'factor':
                self._evaluar(nodo.get('hijo'), pos)
                resultado = self.pop()
            elif tipo in self.OPERADORES:
                hijos = nodo.get('hijos')
                valido = (isinstance(hijos, list) and len(hijos) > 0 and len(hijos) % 2 == 1
                          and all(isinstance(h, dict) for h in hijos[::2])
                          and all(isinstance(h, str) and h in self.OPERADORES[tipo] for h in hijos[1::2])
                          and (tipo != 'condicion' or len(hijos) == 3))
                if not valido:
                    self.error(nodo, f"La estructura del nodo de tipo '{tipo}' es inválida.", pos)
                else:
                    self._evaluar(hijos[0], pos)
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
                                if op in ('MAS', 'MENOS', 'MUL', 'DIV'):
                                    mensaje = 'Operación aritmética con tipos incompatibles (no enteros).'
                                else:
                                    mensaje = f"Comparación con tipos incompatibles. No se puede aplicar '{op}' entre '{izquierda}' y '{derecha}'."
                                self.error(nodo, mensaje, pos)
                        self.push(reducido)
                    resultado = self.pop()
            else:
                self.error(nodo, f"Tipo de expresión desconocido en el árbol sintáctico: '{tipo}'.", pos)
            nodo['tipo_inferido'] = resultado
        self.push(resultado)

    def guardar_arbol_anotado(self, output_file):
        Path(output_file).write_text(json.dumps(self.ast, ensure_ascii=False, indent=2), encoding='utf-8')


def arbol_texto(ast):
    lineas = []
    def visitar(nodo, prefijo=''):
        if not isinstance(nodo, dict):
            lineas.append(prefijo + str(nodo))
            return
        etiqueta = nodo.get('tipo', 'declaracion')
        nombre = nodo.get('nombre', nodo.get('variable', nodo.get('valor', '')))
        tipo = f" [{nodo['tipo_inferido']}]" if 'tipo_inferido' in nodo else ''
        lineas.append(f'{prefijo}{etiqueta} {nombre}{tipo}')
        for k, v in nodo.items():
            if isinstance(v, (dict, list)):
                lineas.append(prefijo + '  ' + k + ':')
                for hijo in v if isinstance(v, list) else [v]:
                    visitar(hijo, prefijo + '    ')
    visitar(ast)
    return '\n'.join(lineas)


def obtener_ast_original(fuente):
    """Ejecuta los scripts originales, sin editarlos, en una carpeta temporal.

    No hay AST previo en esa carpeta. Se bloquea el análisis ante errores léxicos
    reportados por el script o si el sintáctico no produce un AST nuevo.
    """
    sintactico = Path(__file__).resolve().parents[2] / 'Sintactico' / 'analizadorSintactico(1).py'
    contenido = Path(fuente).read_bytes()
    with tempfile.TemporaryDirectory(prefix='semantico-v2-') as tmp:
        carpeta = Path(tmp)
        (carpeta / 'progfte.txt').write_bytes(contenido)
        env = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1')
        proceso = subprocess.run([sys.executable, '-B', str(sintactico)], cwd=tmp,
                                 capture_output=True, encoding='utf-8', env=env, timeout=30)
        log = proceso.stdout + proceso.stderr
        archivo = carpeta / 'progfte.ast.json'
        if proceso.returncode or '[Error lexico]' in log or not archivo.exists():
            return None, log
        return json.loads(archivo.read_text(encoding='utf-8')), log


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    entrada = cli.add_mutually_exclusive_group()
    entrada.add_argument('--fuente', type=Path, help='Ejecuta tus analizadores originales sobre este fuente.')
    entrada.add_argument('--ast', type=Path, help='Analiza un AST existente; su vigencia queda a cargo del usuario.')
    cli.add_argument('--salida', type=Path, default=Path(__file__).parent / 'output')
    args = cli.parse_args()
    log = ''
    try:
        if args.ast:
            ast = json.loads(args.ast.read_text(encoding='utf-8-sig'))
        else:
            fuente = args.fuente or Path(__file__).resolve().parents[2] / 'progfte.txt'
            ast, log = obtener_ast_original(fuente)
    except (OSError, ValueError, subprocess.TimeoutExpired) as e:
        ast, log = None, str(e)
    sem = AnalizadorSemantico()
    if ast is not None:
        sem.analizar(ast)
    exito = ast is not None and not sem.errores
    args.salida.mkdir(parents=True, exist_ok=True)
    datos = dict(exito=exito, fase='semántico' if ast is not None else 'entrada/fases originales',
                 ast=sem.ast, tabla=sem.tabla_simbolos, errores=sem.diagnosticos,
                 log_fases_originales=log, traza_pila=sem.traza_pila)
    (args.salida / 'progfte.sem.v2.json').write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding='utf-8')
    texto = arbol_texto(sem.ast) if exito else '\n'.join(sem.errores) if ast is not None else 'No se analizó: falló la entrada o una fase original.\n' + log
    (args.salida / 'progfte.sem.v2').write_text(texto + '\n', encoding='utf-8')
    if exito:
        print('\n  ✓  Sin errores semánticos.\n')
        print('── Árbol Semántico Anotado ──\n')
        print(texto)
    elif ast is not None:
        print(f'\n  ✗  {len(sem.errores)} error(es) semántico(s):\n')
        for error_semantico in sem.errores:
            print(f'     • {error_semantico}')
        print('\n  No se genera árbol semántico anotado debido a los errores.')
    else:
        print('\n  ✗  No se pudo iniciar el análisis semántico:\n')
        print(texto)
    return 0 if exito else 1


if __name__ == '__main__':
    raise SystemExit(main())
