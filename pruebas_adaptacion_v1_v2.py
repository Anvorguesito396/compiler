"""Regresiones de V1 corregidas en V2 y enlace con semántico V3.

Ejecutar: python -B pruebas_adaptacion_v1_v2.py
Solo escribe el informe en Semantico/SemV3/output.
"""
import contextlib
import io
import json
from pathlib import Path

from Lexico.AnalizadorLexicoV2 import analizar_lexico, analizadorLexico, eliminarComentarios
from Sintactico.AnalizadorSintacticoV2 import AnalizadorSintactico, imprimir_arbol
from Semantico.SemV3.AnalizadorSemanticoV3 import compilar


def ejecutar():
    pruebas = []

    def registrar(nombre, esperado, observado):
        pruebas.append(dict(prueba=nombre, esperado=esperado, observado=observado,
                            resultado='PASS' if observado == esperado else 'FAIL'))

    def programa(decl='', cuerpo=''):
        return f'programa p\ndeclarar\n{decl}\ninicio\n{cuerpo}\nfin'

    for expr in ('x-x', 'x -x', 'x- x', 'x - x'):
        registrar('Resta: ' + expr, True, compilar(programa('ent x=4;', f'x={expr};'))['exito'])
    for decl in ('cad x="";', 'cad x="a/* texto */b";', 'cad x="/* texto */";'):
        r = compilar(programa(decl, 'imprimir(x);'))
        esperado = decl.split('=', 1)[1][:-1]
        registrar('Literal intacto: ' + decl, [True, esperado],
                  [r['exito'], r['ast']['declaraciones'][0]['valor']])
    registrar('Comentario separa palabras', True,
              compilar(programa('ent/* comentario */x;', 'x=1;'))['exito'])
    registrar('Comentario conserva posición', 'a    \n   b', eliminarComentarios('a/* x\n */b'))
    for fuente, fase in [
        (programa('ent x,,y;'), 'sintáctico'),
        (programa('ent x,;'), 'sintáctico'),
        (programa('ent x;', 'x=1; @'), 'léxico'),
        (programa('ent x;', 'x=12abc;'), 'léxico'),
        (programa('ent x;', '/* sin cierre'), 'léxico'),
        (programa('cad x;', 'x="sin cierre;'), 'léxico'),
        (programa('ent x;', 'x=y;'), 'semántico'),
        (programa('ent x;', 'leer)(x);'), 'sintáctico'),
    ]:
        r = compilar(fuente)
        registrar('Fase: ' + fuente.splitlines()[2] + ' / ' + fuente.splitlines()[4],
                  [False, fase, True], [r['exito'], r['fase'], bool(r['errores'])])
        if fase != 'semántico':
            registrar('Bloqueo de AST: ' + fuente, None, r['ast'])
    r=compilar(programa('ent x;', '/* uno\n dos */\nx="a";'))
    registrar('Posición después de comentario multilínea', [7, 1],
              [r['errores'][0]['linea'], r['errores'][0]['columna']])
    tokens, errores = analizar_lexico('x x\nx')
    registrar('Posiciones de ID repetido', [[1,1],[1,3],[2,1]],
              [[t.linea,t.columna] for t in tokens if t.tipo=='ID'])
    originales, errores = analizadorLexico('x=x-1;')
    registrar('Código compartido del ID original', True, originales[0][5] == originales[2][5])
    registrar('Tuplas originales sin error', [], errores)
    r=compilar(programa('ent x;', 'x='+'1'*5000+';'))
    registrar('Literal entero largo sin conversión de valor', True, r['exito'])
    t,_=analizar_lexico(programa('ent x;', 'x=1;'))
    parser=AnalizadorSintactico(t)
    a=parser.parsear()
    with contextlib.redirect_stdout(io.StringIO()) as salida:
        imprimir_arbol(a)
    registrar('Impresión original del árbol', True,
              bool(salida.getvalue()) and 'x' in salida.getvalue())
    raiz=Path(__file__).resolve().parent
    for nombre,fase,cantidad in [('progfte1.txt','semántico',0),
                                 ('progfte2.txt','semántico',30),
                                 ('progfte2_lexico.txt','léxico',6)]:
        r=compilar((raiz/nombre).read_text(encoding='utf-8-sig'))
        registrar(nombre,[fase,cantidad],[r['fase'],len(r['errores'])])
    informe=dict(total=len(pruebas),aprobadas=sum(p['resultado']=='PASS' for p in pruebas),pruebas=pruebas)
    salida=raiz/'Semantico/SemV3/output/resultados_adaptacion_v1_v2.json'
    salida.parent.mkdir(parents=True,exist_ok=True)
    salida.write_text(json.dumps(informe,ensure_ascii=False,indent=2),encoding='utf-8')
    for p in pruebas:
        if p['resultado']=='FAIL':
            print(p)
    print(f"TOTAL: {informe['aprobadas']}/{informe['total']}")
    return int(informe['aprobadas'] != informe['total'])


if __name__ == '__main__':
    raise SystemExit(ejecutar())
