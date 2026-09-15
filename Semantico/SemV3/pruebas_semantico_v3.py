"""Pruebas de fuente a semántica, ubicaciones, compatibilidad y CLI de V2/V2/V3."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from Lexico.AnalizadorLexicoV2 import analizar_lexico
from Sintactico.AnalizadorSintacticoV2 import analizar_fuente
from Semantico.SemV3.AnalizadorSemanticoV3 import AnalizadorSemantico, arbol_texto, compilar, formatear_diagnostico
from Semantico.SemV2.AnalizadorSemanticoV2 import obtener_ast_original


def programa(decl='', cuerpo=''):
    return f'programa prueba\ndeclarar\n{decl}\ninicio\n{cuerpo}\nfin'


def ejecutar():
    raiz = Path(__file__).resolve().parents[2]
    anteriores = [raiz / p for p in ('Lexico/AnalizadorLexico.py', 'Sintactico/analizadorSintactico(1).py',
                                    'Semantico/SemV1/AnalizadorSemantico.py', 'Semantico/SemV2/AnalizadorSemanticoV2.py')]
    antes = [hashlib.sha256(p.read_bytes()).hexdigest() for p in anteriores]
    pruebas = []
    def registrar(nombre, esperado, observado, ok):
        pruebas.append(dict(prueba=nombre, esperado=esperado, observado=observado, resultado='PASS' if ok else 'FAIL'))
    casos = [
        ('Programa vacío', '', '', None),
        ('Entero', 'ent x;', 'x = 1;', None),
        ('Cadena', 'cad x;', 'x = "hola";', None),
        ('Booleano', 'bool x;', 'x = verdadero;', None),
        ('Inicialización simple múltiple', 'ent x = 1, y = x;', '', None),
        ('Inicializador incompatible', 'ent x = "a";', '', 'semántico'),
        ('Inicializador no declarado', 'ent x = y;', '', 'semántico'),
        ('Duplicada', 'ent x, x;', '', 'semántico'),
        ('Duplicada otro tipo', 'ent x; cad x;', '', 'semántico'),
        ('Asignación incompatible', 'ent x;', 'x = falso;', 'semántico'),
        ('Destino no declarado', '', 'x = 1;', 'semántico'),
        ('Uso no declarado con declaraciones', 'ent x;', 'x = y;', 'semántico'),
        ('Leer no declarado', 'ent x;', 'leer(y);', 'semántico'),
        ('Imprimir no declarado', 'ent x;', 'imprimir(y);', 'semántico'),
        ('Leer declarado', 'cad x;', 'leer(x);', None),
        ('Imprimir tres tipos', '', 'imprimir(1); imprimir("a"); imprimir(falso);', None),
        ('Precedencia y paréntesis', 'ent x;', 'x = (2 + 3) * 4 / 2 - 1;', None),
        ('Si válido', 'ent x;', 'si (1 < 2) entonces x = 1; sino x = 2; fin', None),
        ('Error entonces', 'ent x;', 'si (1 < 2) entonces x = "a"; fin', 'semántico'),
        ('Error sino', 'ent x;', 'si (1 < 2) entonces sino x = falso; fin', 'semántico'),
        ('Error anidado', 'ent x;', 'si (1 < 2) entonces si (2 > 1) entonces leer(y); fin fin', 'semántico'),
        ('Condición inválida y ambas ramas', 'ent x;', 'si (1 < "a") entonces leer(y); sino x = falso; fin', 'semántico'),
        ('Condición sin comparación conserva gramática', '', 'si (verdadero) entonces fin', 'sintáctico'),
        ('Inicializador compuesto fuera de gramática', 'ent x = 1 + 2;', '', 'sintáctico'),
        ('Comparación en asignación fuera de gramática', 'bool x;', 'x = 1 < 2;', 'sintáctico'),
        ('Negación unaria fuera de gramática', 'ent x;', 'x = -1;', 'sintáctico'),
        ('Falta punto y coma', 'ent x;', 'x = 1', 'sintáctico'),
        ('Falta operando', 'ent x;', 'x = 1 + ;', 'sintáctico'),
        ('Operandos adyacentes', 'ent x;', 'x = 1 2;', 'sintáctico'),
        ('Paréntesis huérfano', 'ent x;', 'x = 1);', 'sintáctico'),
        ('Paréntesis sin cerrar', '', 'imprimir((1 + 2);', 'sintáctico'),
        ('Expresión vacía', '', 'imprimir();', 'sintáctico'),
        ('Carácter inválido', '', '@', 'léxico'),
        ('Cadena sin cierre', '', 'imprimir("hola);', 'léxico'),
        ('Comentario sin cierre', '', '/* comentario', 'léxico'),
        ('Identificador con guion bajo', 'ent mi_var;', '', 'léxico'),
        ('Número con letras', '', 'imprimir(12abc);', 'léxico'),
        ('Comentarios dentro de cadena', '', 'imprimir("/* texto */");', None),
        ('Comentarios entre tokens', 'ent/* comentario */x;', 'x=1;', None),
        ('Tokens repetidos', 'ent x;', 'x = 1; x = x + x; imprimir(x);', None),
    ]
    for nombre, decl, cuerpo, fase in casos:
        r = compilar(programa(decl, cuerpo))
        ok = r['exito'] if fase is None else not r['exito'] and r['fase'] == fase and bool(r['errores'])
        registrar(nombre, fase or 'éxito', dict(fase=r['fase'], errores=r['errores']), ok)
    mensajes_v1 = [
        ('Variable duplicada', programa('ent x, x;', ''), "Variable 'x' declarada múltiple veces."),
        ('Destino no declarado', programa('', 'x = 1;'), "Variable 'x' no declarada."),
        ('Variable no declarada en lectura', programa('', 'leer(x);'), "Variable 'x' no declarada en lectura."),
        ('Uso no declarado', programa('ent x;', 'x = y;'), "Uso de variable 'y' no declarada."),
        ('Asignación incompatible', programa('ent x;', 'x = "a";'), "Incompatibilidad de tipos en asignación a 'x'. No se puede asignar 'cad' a una variable de tipo 'ent'."),
        ('Aritmética incompatible', programa('ent x; cad y;', 'x = y + 1;'), 'Operación aritmética con tipos incompatibles (no enteros).'),
    ]
    for nombre, codigo, esperado in mensajes_v1:
        r = compilar(codigo)
        observado = r['errores'][0]['mensaje'] if r['errores'] else None
        registrar('Mensaje V1: ' + nombre, esperado, observado, observado == esperado)
    ejemplo_formato = dict(fase='semántico', linea=9, columna=7,
                           mensaje='Operación aritmética con tipos incompatibles (no enteros).')
    formato_esperado = 'Línea 9, columna 7: Error semántico: Operación aritmética con tipos incompatibles (no enteros).'
    registrar('Formato visible estilo V1', formato_esperado, formatear_diagnostico(ejemplo_formato),
              formatear_diagnostico(ejemplo_formato) == formato_esperado)
    valores = {'ent':'2', 'cad':'"a"', 'bool':'verdadero'}
    for op in ('+', '-', '*', '/', '==', '<', '>'):
        for izquierda, a in valores.items():
            for derecha, b in valores.items():
                valido = izquierda == derecha if op == '==' else izquierda == derecha == 'ent'
                cuerpo = f'si ({a} {op} {b}) entonces fin' if op in ('==','<','>') else f'imprimir({a} {op} {b});'
                r = compilar(programa('', cuerpo))
                registrar(f'Operadores: {izquierda} {op} {derecha}', valido, r['errores'],
                          r['exito'] == valido and (valido or r['fase'] == 'semántico'))

    ubicaciones = [
        ('ID repetido exacto', 'ent x;', 'x = y;\nleer(y);', [(5,5),(6,6)]),
        ('Inicializador exacto', 'ent x = "a";', '', [(3,9)]),
        ('Inicializador ID exacto', 'ent x = y;', '', [(3,9)]),
        ('Segunda declaración exacta', 'ent x, x;', '', [(3,8)]),
        ('Operador exacto', 'ent x;', 'x = 1 + verdadero;', [(5,7)]),
        ('Segundo operador exacto', 'ent x;', 'x = 1 + 2 + verdadero;', [(5,11)]),
        ('Después de comentario multilínea', 'ent x;', '/* uno\n dos */\n x = y;', [(7,6)]),
        ('Después de tabulador', 'ent x;', '\t x = y;', [(5,7)]),
        ('Comparación exacta', '', 'si (1 < "a") entonces fin', [(5,7)]),
    ]
    for nombre, decl, cuerpo, esperado in ubicaciones:
        r = compilar(programa(decl, cuerpo))
        observado = [(d['linea'], d['columna']) for d in r['errores']]
        registrar(nombre, esperado, observado, observado == esperado)
    tokens, errores = analizar_lexico('x\r\n/* a\r\nb */ x\rx')
    posiciones = [(t.linea,t.columna) for t in tokens if t.tipo == 'ID']
    registrar('CRLF y CR conservan líneas', [(1,1),(3,6),(4,1)], posiciones, posiciones == [(1,1),(3,6),(4,1)] and not errores)
    r = compilar(programa('ent x;', 'x = ;\nimprimir();'))
    registrar('Recuperación de dos errores sintácticos', 2, len(r['errores']), r['fase'] == 'sintáctico' and len(r['errores']) == 2 and r['ast'] is None)
    r = compilar(programa('ent x;', 'si (1 < "a") entonces leer(y); sino x = falso; fin'))
    registrar('Condición y ramas acumulan tres errores', 3, len(r['errores']), len(r['errores']) == 3)
    r = analizar_fuente(programa('ent x;', 'x = y;'))
    registrar('Sintáctico delega variable no declarada', 'AST sin error sintáctico', r['errores'], r['exito'] and r['ast'] is not None)
    r = compilar(programa('ent x;', 'x = 1 + 2 * 3;'))
    sem = AnalizadorSemantico()
    sem.analizar(r['ast'])
    sem.analizar(r['ast'])
    registrar('Pila y reinicio', 'vacía, profundidad >= 3, sin errores', len(sem.errores), not sem.errores and not sem.pila_semantica and max(t['profundidad'] for t in sem.traza_pila) >= 3)
    r = compilar(programa('ent x;', 'si (1 < 2) entonces x = 1; sino x = 2; fin'))
    texto = arbol_texto(r['ast'])
    registrar('Árbol anotado sin metadatos como ramas', 'si, ramas, x [ent]', texto,
              all(s in texto for s in ('si ', 'entonces:', 'sino:', 'asignacion x [ent]')) and 'ubicacion' not in texto)

    # Compatibilidad con árboles generados por el parser original sobre fuentes válidos.
    def normalizar(n):
        if isinstance(n, dict):
            return {k:normalizar(v) for k,v in n.items() if k not in ('linea','columna') and not k.startswith('ubicacion')}
        if isinstance(n,list):
            return [normalizar(h) for h in n]
        return n
    with tempfile.TemporaryDirectory() as tmp:
        fuente = Path(tmp) / 'progfte.txt'
        for nombre, decl, cuerpo in [('Asignación', 'ent x;', 'x = (1 + 2) * 3;'), ('Declaración múltiple', 'ent x = 1, y = x;', 'leer(y);'), ('Si anidado', 'ent x;', 'si (1 < 2) entonces si (2 > 1) entonces x=1; fin sino x=2; fin'), ('Cadena', 'cad x="hola";', 'imprimir(x);')]:
            codigo = programa(decl,cuerpo)
            fuente.write_text(codigo, encoding='utf-8')
            original, log = obtener_ast_original(fuente)
            nuevo = analizar_fuente(codigo)
            registrar('Compatibilidad AST: '+nombre, 'estructura original', nuevo['errores'], original is not None and normalizar(original) == normalizar(nuevo['ast']))
        salida = Path(tmp) / 'salida'
        env = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1')
        for nombre, codigo, fase, retorno in [('Éxito', programa('ent x;','x=1;'),'semántico',0),
                ('Error semántico',programa('ent x;','leer(y);'),'semántico',1),
                ('Error sintáctico',programa('','imprimir();'),'sintáctico',1),
                ('Error léxico','@','léxico',1),('Codificación inválida',b'\xff','entrada',1),('Fuente ausente',None,'entrada',1)]:
            if codigo is not None:
                fuente.write_bytes(codigo) if isinstance(codigo,bytes) else fuente.write_text(codigo,encoding='utf-8')
            ruta = fuente if codigo is not None else Path(tmp)/'ausente.txt'
            p = subprocess.run([sys.executable,'-B',str(raiz/'Semantico/SemV3/AnalizadorSemanticoV3.py'),'--fuente',str(ruta),'--salida',str(salida)],cwd=tmp,env=env,capture_output=True,timeout=15)
            datos = json.loads((salida/'progfte.sem.v3.json').read_text(encoding='utf-8'))
            ast_guardado = json.loads((salida/'progfte.ast.v2.json').read_text(encoding='utf-8'))
            registrar('CLI V3: '+nombre, dict(fase=fase,retorno=retorno), dict(fase=datos['fase'],retorno=p.returncode),
                      datos['fase'] == fase and p.returncode == retorno and (fase == 'semántico' or ast_guardado is None))
        for script, archivo in [('Lexico/AnalizadorLexicoV2.py','progfte.lex.v2.json'),('Sintactico/AnalizadorSintacticoV2.py','progfte.sin.v2.json')]:
            for codigo, retorno in [(programa('','imprimir(1);'),0),('@',1),(b'\xff',1)]:
                fuente.write_bytes(codigo) if isinstance(codigo,bytes) else fuente.write_text(codigo,encoding='utf-8')
                p = subprocess.run([sys.executable,'-B',str(raiz/script),str(fuente),'--salida',str(salida)],cwd=tmp,env=env,capture_output=True,timeout=15)
                datos = json.loads((salida/archivo).read_text(encoding='utf-8'))
                registrar(f'CLI independiente {script}: {codigo!r}',retorno,p.returncode,p.returncode == retorno and datos['exito'] == (retorno == 0))
    despues = [hashlib.sha256(p.read_bytes()).hexdigest() for p in anteriores]
    registrar('Versiones anteriores intactas',antes,despues,antes == despues)
    informe = dict(total=len(pruebas), aprobadas=sum(p['resultado']=='PASS' for p in pruebas), pruebas=pruebas)
    (Path(__file__).parent / 'output').mkdir(parents=True, exist_ok=True)
    (Path(__file__).parent / 'output' / 'resultados_semantico_v3.json').write_text(json.dumps(informe,ensure_ascii=False,indent=2),encoding='utf-8')
    for p in pruebas:
        if p['resultado']=='FAIL':
            print(p)
    print(f"TOTAL: {informe['aprobadas']}/{informe['total']}")
    return int(informe['aprobadas'] != informe['total'])


if __name__ == '__main__':
    raise SystemExit(ejecutar())
