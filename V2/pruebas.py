"""Pruebas reproducibles; informe JSON con esperado, observado y resultado."""
import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from compilador import AnalizadorSemantico, arbol_texto, compilar


def programa(declaraciones='', cuerpo=''):
    return f'programa prueba\ndeclarar\n{declaraciones}\ninicio\n{cuerpo}\nfin'


CASOS = [
    ('Programa vacío', '', '', None),
    ('Asignación ent', 'ent x;', 'x = 2;', None),
    ('Asignación cad', 'cad x;', 'x = "hola";', None),
    ('Asignación bool', 'bool x;', 'x = verdadero;', None),
    ('Inicialización incompatible', 'ent x = "hola";', '', 'Asignación incompatible'),
    ('Inicialización compatible', 'ent x = 2, y = x + 3;', '', None),
    ('Referencia futura en inicialización', 'ent x = y, y = 2;', '', 'no declarada'),
    ('Autorreferencia inicial', 'ent x = x;', '', 'no declarada'),
    ('Duplicada mismo tipo', 'ent x; ent x;', '', 'declarada varias veces'),
    ('Duplicada otro tipo', 'ent x; cad x;', '', 'declarada varias veces'),
    ('Destino inexistente', '', 'x = 1;', 'no declarada'),
    ('Operando inexistente', 'ent x;', 'x = y + 2;', 'no declarada'),
    ('Leer inexistente', '', 'leer(x);', 'no declarada'),
    ('Imprimir inexistente', '', 'imprimir(x);', 'no declarada'),
    ('Lectura válida', 'cad x;', 'leer(x);', None),
    ('Impresión de tres tipos', '', 'imprimir(1); imprimir("hola"); imprimir(falso);', None),
    ('Cadena con comillas sin duplicar', 'cad x = "hola";', 'imprimir(x);', None),
    ('Aritmética y paréntesis', 'ent x;', 'x = (2 + 3) * 4 / 2 - 1;', None),
    ('Suma ent bool', 'ent x;', 'x = 1 + verdadero;', 'Operación incompatible'),
    ('Suma de cadenas', 'cad x;', 'x = "a" + "b";', 'Operación incompatible'),
    ('Asignación tipos distintos', 'bool x;', 'x = 1;', 'Asignación incompatible'),
    ('Si válido', 'ent x;', 'si (1 < 2) entonces x = 1; sino x = 2; fin', None),
    ('Si con booleano directo', 'bool b = verdadero;', 'si (b) entonces imprimir(b); fin', None),
    ('Si con condición ent', '', 'si (1) entonces fin', 'condición debe ser bool'),
    ('Si con condición cad', '', 'si ("hola") entonces fin', 'condición debe ser bool'),
    ('Error en entonces', 'ent x;', 'si (1 < 2) entonces x = "a"; fin', 'Asignación incompatible'),
    ('Error en sino', 'ent x;', 'si (1 < 2) entonces sino x = "a"; fin', 'Asignación incompatible'),
    ('Error anidado', '', 'si (verdadero) entonces si (falso) entonces leer(y); fin fin', 'no declarada'),
    ('Comparación mixta', '', 'si (1 < "a") entonces fin', 'Operación incompatible'),
    ('Orden entre bool', '', 'si (verdadero > falso) entonces fin', 'Operación incompatible'),
    ('Igualdad cad', '', 'si ("a" == "b") entonces fin', None),
    ('Igualdad bool', '', 'si (verdadero == falso) entonces fin', None),
    ('Igualdad mixta', '', 'si (1 == verdadero) entonces fin', 'Operación incompatible'),
    ('Asignar comparación', 'bool b;', 'b = 1 < 2;', None),
    ('Falta punto y coma', 'ent x;', 'x = 1', 'sintáctico'),
    ('Falta operando', 'ent x;', 'x = 1 + ;', 'sintáctico'),
    ('Expresión vacía', '', 'imprimir();', 'sintáctico'),
    ('Paréntesis sin cierre', '', 'imprimir((1 + 2);', 'sintáctico'),
    ('Carácter inválido', '', '@', 'léxico'),
    ('Cadena sin cierre', '', 'imprimir("hola);', 'léxico'),
    ('Comentario sin cierre', '', '/* hola', 'léxico'),
    ('Comentario multilínea', 'ent x;', '/* primera\nsegunda */ x = 2;', None),
    ('Comentario dentro de cadena', '', 'imprimir("/* texto */");', None),
    ('Identificador repetido', 'ent x;', 'x = 1; x = x + x; imprimir(x);', None),
]


def main():
    registros = []
    def registrar(nombre, esperado, observado, ok):
        registros.append(dict(prueba=nombre, esperado=esperado, observado=observado, resultado='PASS' if ok else 'FAIL'))
    for nombre, decls, cuerpo, esperado in CASOS:
        r = compilar(programa(decls, cuerpo))
        mensajes = [str(e) for e in r['errores']]
        ok = r['exito'] if esperado is None else (not r['exito'] and any(esperado in m for m in mensajes))
        registrar(nombre, esperado or 'Sin errores', mensajes or 'Sin errores', ok)

    # Matriz completa de operadores y pares de tipos: 7 * 3 * 3 = 63 casos.
    valores = {'ent': '2', 'cad': '"a"', 'bool': 'verdadero'}
    for op in ('+', '-', '*', '/', '<', '>', '=='):
        for izq, vi in valores.items():
            for der, vd in valores.items():
                valido = (izq == der) if op == '==' else izq == der == 'ent'
                r = compilar(programa('', f'imprimir({vi} {op} {vd});'))
                registrar(f'Matriz {izq} {op} {der}', valido, r['exito'], r['exito'] == valido)

    r = compilar(programa('ent x;', 'x = y;\nleer(z);'))
    posiciones = [(e.linea, e.columna) for e in r['errores']]
    registrar('Ubicaciones exactas y múltiples errores', [(5, 5), (6, 6)], posiciones, posiciones == [(5, 5), (6, 6)])
    r = compilar(programa('ent x;', 'x = (2 + 3) * 4;'))
    expr = r['ast']['sentencias'][0]['expresion']
    registrar('Precedencia preservada', '* sobre +', expr['operador'], expr['operador'] == '*' and expr['izquierda']['operador'] == '+')
    r = compilar(programa('ent x;', 'x = 2 + 3 * 4;'))
    expr = r['ast']['sentencias'][0]['expresion']
    registrar('Producto antes de suma', '+ sobre *', expr['operador'], expr['operador'] == '+' and expr['derecha']['operador'] == '*')
    sem = AnalizadorSemantico()
    sem.analizar(copy.deepcopy(r['ast']))
    sem.analizar(copy.deepcopy(r['ast']))
    registrar('Reutilizar analizador limpia estado', 0, len(sem.errores), not sem.errores)
    registrar('Pila reduce y queda vacía', 'vacía con profundidad >= 3', len(sem.pila_semantica), not sem.pila_semantica and max(x['profundidad'] for x in sem.traza_pila) >= 3)
    for nodo in (None, {}, {'tipo': 'binaria', 'operador': '+'}, {'tipo': 'expresion', 'hijos': []}):
        sem = AnalizadorSemantico()
        tipo = sem.evaluar_expresion(nodo)
        registrar(f'AST inválido {nodo}', 'error con diagnóstico', tipo, tipo == 'error' and bool(sem.errores) and not sem.pila_semantica)
    r = compilar(programa('ent x;', 'si (verdadero) entonces x = 1; sino x = 2; fin'))
    texto = arbol_texto(r['ast'])
    registrar('Árbol con ramas y destino anotado', 'si, entonces, sino, x [ent]', texto, all(s in texto for s in ('si ', 'entonces:', 'sino:', 'asignacion x [ent]')))

    # CLI real en un directorio temporal: éxito, fallo y ausencia de AST obsoleto.
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        fuente = base / 'progfte.txt'
        salida = base / 'salida'
        comando = [sys.executable, '-B', str(Path(__file__).with_name('compilador.py')), str(fuente), '--salida', str(salida)]
        for nombre, codigo, esperado in [('CLI válida', programa('ent x;', 'x = 1;'), 0), ('CLI error sintáctico', programa('', 'imprimir();'), 1), ('CLI error léxico', '@', 1)]:
            fuente.write_text(codigo, encoding='utf-8')
            proceso = subprocess.run(comando, cwd=tmp, capture_output=True)
            datos = json.loads((salida / 'progfte.sem.json').read_text(encoding='utf-8'))
            ok = proceso.returncode == esperado and (datos['ast'] is None if esperado else datos['exito'])
            registrar(nombre + ' desde otra carpeta', esperado, proceso.returncode, ok)

    informe = dict(total=len(registros), aprobadas=sum(r['resultado'] == 'PASS' for r in registros), pruebas=registros)
    destino = Path(__file__).with_name('resultados_pruebas.json')
    destino.write_text(json.dumps(informe, ensure_ascii=False, indent=2), encoding='utf-8')
    for r in registros:
        print(f"{r['resultado']}: {r['prueba']}")
    print(f"TOTAL: {informe['aprobadas']}/{informe['total']}")
    return int(informe['total'] != informe['aprobadas'])


if __name__ == '__main__':
    raise SystemExit(main())
