"""Pruebas del semántico compatible y de integración con scripts originales."""
import hashlib
import json
from pathlib import Path
import tempfile

from AnalizadorSemanticoV2 import AnalizadorSemantico, arbol_texto, obtener_ast_original


def ejecutar():
    resultados = []
    raiz = Path(__file__).resolve().parents[2]
    originales = [raiz / 'Lexico/AnalizadorLexico.py', raiz / 'Sintactico/analizadorSintactico(1).py', raiz / 'Semantico/SemV1/AnalizadorSemantico.py']
    hashes = [hashlib.sha256(p.read_bytes()).hexdigest() for p in originales]
    def guardar(nombre, esperado, observado, ok):
        resultados.append(dict(prueba=nombre, esperado=esperado, observado=observado, resultado='PASS' if ok else 'FAIL'))
    casos = [
        ('Asignación válida', 'ent x;', 'x = 2;', None),
        ('Aritmética válida', 'ent x;', 'x = (2 + 3) * 4;', None),
        ('Asignación incompatible', 'ent x;', 'x = "hola";', 'Incompatibilidad de tipos en asignación'),
        ('Declaración duplicada', 'ent x; cad x;', '', 'declarada múltiple veces'),
        ('Inicializador incompatible', 'ent x = "hola";', '', 'Incompatibilidad de tipos en asignación'),
        ('Inicializador entero', 'ent x = 2;', '', None),
        ('Inicializador booleano', 'bool b = verdadero;', '', None),
        ('Inicializador cadena', 'cad c = "hola";', '', None),
        ('Inicializador ID', 'ent x = 2, y = x;', '', None),
        ('Inicializador ID no declarado', 'ent x = y;', '', 'no declarada'),
        ('Error en entonces', 'ent x;', 'si (1 < 2) entonces x = "a"; fin', 'Incompatibilidad de tipos en asignación'),
        ('Error en sino', 'ent x;', 'si (1 < 2) entonces sino x = "a"; fin', 'Incompatibilidad de tipos en asignación'),
        ('Error anidado', 'ent x;', 'si (1 < 2) entonces si (2 > 1) entonces x = falso; fin fin', 'Incompatibilidad de tipos en asignación'),
        ('Comparación incompatible', '', 'si (1 < "a") entonces fin', 'Comparación con tipos incompatibles'),
        ('Igualdad bool', '', 'si (verdadero == falso) entonces fin', None),
        ('Igualdad cad', '', 'si ("a" == "b") entonces fin', None),
        ('Lectura e impresión', 'ent x;', 'leer(x); imprimir(x);', None),
        ('Suma incompatible', 'ent x;', 'x = 1 + verdadero;', 'Operación aritmética con tipos incompatibles'),
    ]
    with tempfile.TemporaryDirectory() as tmp:
        fuente = Path(tmp) / 'progfte.txt'
        for nombre, decl, cuerpo, esperado in casos:
            fuente.write_text(f'programa prueba\ndeclarar\n{decl}\ninicio\n{cuerpo}\nfin', encoding='utf-8')
            ast, log = obtener_ast_original(fuente)
            sem = AnalizadorSemantico()
            if ast is not None:
                sem.analizar(ast)
            observado = sem.errores if ast is not None else log
            ok = ast is not None and ((not sem.errores) if esperado is None else any(esperado in e for e in sem.errores))
            guardar('Integración original: ' + nombre, esperado or 'Sin errores', observado, ok)
        for nombre, codigo in [('Léxico inválido', 'programa p declarar inicio @ fin'), ('Sintaxis inválida', 'programa p declarar inicio imprimir(); fin')]:
            fuente.write_text(codigo, encoding='utf-8')
            ast, log = obtener_ast_original(fuente)
            guardar(nombre + ' bloquea AST', None, ast, ast is None)

    # ASTs con exactamente las estructuras del sintáctico actual.
    hojas = {'ent': {'tipo':'numero','valor':'2'}, 'cad': {'tipo':'cadena','valor':'"a"'}, 'bool': {'tipo':'bool','valor':'verdadero'}}
    for op in ('MAS','MENOS','MUL','DIV','IGUAL','MAYOR','MENOR'):
        clase = 'expresion' if op in ('MAS','MENOS') else 'termino' if op in ('MUL','DIV') else 'condicion'
        for izq in hojas:
            for der in hojas:
                sem = AnalizadorSemantico()
                valido = izq == der if op == 'IGUAL' else izq == der == 'ent'
                tipo, _ = sem.evaluar_expresion({'tipo':clase,'hijos':[dict(hojas[izq]),op,dict(hojas[der])]})
                esperado = ('bool' if clase == 'condicion' else 'ent') if valido else 'error'
                guardar(f'Tipos: {izq} {op} {der}', esperado, tipo, tipo == esperado and bool(sem.errores) == (not valido) and not sem.pila_semantica)
    for nodo in (None, {}, {'tipo':'expresion','hijos':[]}, {'tipo':'termino','hijos':[hojas['ent'],'MAS',hojas['ent']]}, {'tipo':'factor'}, {'tipo':'condicion','hijos':[hojas['ent']]}):
        sem = AnalizadorSemantico()
        tipo, _ = sem.evaluar_expresion(nodo)
        guardar(f'AST inválido {nodo}', 'error con diagnóstico', tipo, tipo == 'error' and bool(sem.errores) and not sem.pila_semantica)
    ast = {'tipo':'programa','declaraciones':[{'nombre':'x','tipo_dato':'ent','valor':None}], 'sentencias':[
        {'tipo':'si','linea':7,'condicion':{'tipo':'condicion','hijos':[dict(hojas['ent']),'MENOR',dict(hojas['ent'])]},
         'entonces':[{'tipo':'asignacion','variable':'x','expresion':dict(hojas['ent'])}],
         'sino':[{'tipo':'leer','variable':'y'}]}]}
    sem = AnalizadorSemantico()
    sem.analizar(ast)
    guardar('Línea heredada sin columna inventada', {'linea':7,'columna':None}, sem.diagnosticos[0], sem.diagnosticos[0]['linea'] == 7 and sem.diagnosticos[0]['columna'] is None)
    texto = arbol_texto(sem.ast)
    guardar('Árbol conserva ramas y tipos', 'si, entonces, sino, x [ent]', texto, all(x in texto for x in ('si ', 'entonces:', 'sino:', 'asignacion x [ent]')))
    sem.analizar(ast)
    guardar('Reanálisis sin acumular errores', 1, len(sem.errores), len(sem.errores) == 1)
    guardar('Fuentes originales intactas', hashes, [hashlib.sha256(p.read_bytes()).hexdigest() for p in originales], hashes == [hashlib.sha256(p.read_bytes()).hexdigest() for p in originales])
    informe = dict(total=len(resultados), aprobadas=sum(r['resultado'] == 'PASS' for r in resultados), pruebas=resultados)
    (Path(__file__).parent / 'output').mkdir(parents=True, exist_ok=True)
    (Path(__file__).parent / 'output' / 'resultados_semantico_v2.json').write_text(json.dumps(informe, ensure_ascii=False, indent=2), encoding='utf-8')
    for r in resultados:
        if r['resultado'] == 'FAIL':
            print(r)
    print(f"TOTAL: {informe['aprobadas']}/{informe['total']}")
    return int(informe['total'] != informe['aprobadas'])


if __name__ == '__main__':
    raise SystemExit(ejecutar())
