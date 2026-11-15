"""Prueba una copia exacta del batch y analizadores, sin tocar el fuente del usuario."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import shlex
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent


def ejecutar_tres_direcciones(texto):
    lineas = [linea.strip() for linea in texto.splitlines() if linea.strip()]
    etiquetas = {linea[:-1]: i for i, linea in enumerate(lineas) if linea.endswith(':')}
    memoria, impresiones = {}, []

    def valor(s):
        if s.startswith('"'):
            return s[1:-1]
        if s in ('verdadero', 'falso'):
            return s == 'verdadero'
        if s.lstrip('-').isdigit():
            return int(s)
        return memoria[s]

    pc = 0
    pasos = 0
    while pc < len(lineas):
        pasos += 1
        assert pasos < 1000
        linea = lineas[pc]
        if linea.endswith(':'):
            pc += 1
            continue
        partes = shlex.split(linea, posix=False)
        if partes[0] == 'fin':
            break
        if partes[0] == 'goto':
            pc = etiquetas[partes[1]]
            continue
        if partes[0] == 'ifFalse':
            if not valor(partes[1]):
                pc = etiquetas[partes[3]]
                continue
        elif partes[0] == 'imprimir':
            impresiones.append(valor(partes[1]))
        elif len(partes) == 3 and partes[1] == '=':
            s = partes[2]
            memoria[partes[0]] = -valor(s[1:]) if s.startswith('-') else valor(s)
        elif len(partes) == 5 and partes[1] == '=':
            x, op, y = valor(partes[2]), partes[3], valor(partes[4])
            memoria[partes[0]] = {
                '+':lambda:x+y, '-':lambda:x-y, '*':lambda:x*y, '/':lambda:x//y,
                '>':lambda:x>y, '<':lambda:x<y, '==':lambda:x==y,
            }[op]()
        else:
            raise ValueError('Instrucción de tres direcciones inesperada: ' + linea)
        pc += 1
    return impresiones


def ejecutar_triplos(datos):
    memoria, valores, impresiones = {}, {}, []
    triplos = datos['triplos']

    def valor(arg):
        if arg.startswith('['):
            return valores[int(arg[1:-1])]
        if arg.startswith('"'):
            return arg[1:-1]
        if arg in ('verdadero', 'falso'):
            return arg == 'verdadero'
        if arg.lstrip('-').isdigit():
            return int(arg)
        if arg not in memoria:
            raise ValueError('Variable sin valor en los triplos: ' + arg)
        return memoria[arg]

    pc = 0
    pasos = 0
    while pc < len(triplos):
        pasos += 1
        if pasos > 1000:
            raise ValueError('Más de 1000 instrucciones')
        t = triplos[pc]
        op, a, b = t['op'], t['arg1'], t['arg2']
        if op == '=':
            memoria[b] = valor(a)
        elif op == 'IMPRIMIR':
            impresiones.append(valor(a))
        elif op == 'JMP':
            pc = b
            continue
        elif op == 'JMPF':
            if not valor(a):
                pc = b
                continue
        elif op == 'NEG':
            valores[pc] = -valor(a)
        elif op == 'LEER':
            raise ValueError('Este caso necesita entrada interactiva')
        else:
            x, y = valor(a), valor(b)
            valores[pc] = {
                'MAS': lambda: x+y, 'MENOS': lambda: x-y,
                'MUL': lambda: x*y, 'DIV': lambda: x//y,
                'MAYOR': lambda: x>y, 'MENOR': lambda: x<y,
                'IGUAL': lambda: x==y,
            }[op]()
        pc += 1
    return impresiones


def programa(decl, cuerpo):
    return f'programa prueba\ndeclarar\n{decl}\ninicio\n{cuerpo}\nfin'


def main():
    resultados = []
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONIOENCODING='utf-8')
    originales = [ROOT/'progfte.txt', ROOT/'compilar_todo_v2.bat',
                  *list((ROOT/'entrega').glob('*.py')),
                  ROOT/'codigo3D/Codigo_triplos_indirectos.py', ROOT/'codigo3D/Codigo_triplos_indirectos_v2.py']
    hashes = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in originales}
    with tempfile.TemporaryDirectory(prefix='revision-intermedio-') as tmp:
        carpeta = Path(tmp)
        shutil.copy2(ROOT/'compilar_todo_v2.bat', carpeta/'compilar_todo_v2.bat')
        for sub in ('entrega', 'codigo3D'):
            (carpeta/sub).mkdir()
            for p in (ROOT/sub).glob('*.py'):
                shutil.copy2(p, carpeta/sub/p.name)

        def correr(nombre, fuente, esperado=None, rechazo=None):
            (carpeta/'progfte.txt').write_text(fuente, encoding='utf-8')
            p = subprocess.run(['cmd.exe', '/d', '/c', 'compilar_todo_v2.bat'],
                               cwd=carpeta, env=env, capture_output=True,
                               encoding='utf-8', errors='replace', timeout=20)
            sem = json.loads((carpeta/'codigo3D/output_v2/analisis.json').read_text(encoding='utf-8'))
            item = dict(caso=nombre, fuente=fuente, retorno=p.returncode,
                        fase=sem['fase'], errores=sem['errores'], consola=p.stdout+p.stderr)
            if rechazo:
                item.update(esperado='rechazo '+rechazo,
                            cumple=p.returncode != 0 and sem['fase'] == rechazo)
            elif p.returncode:
                item.update(esperado=esperado, cumple=False)
            else:
                datos = json.loads((carpeta/'codigo3D/output_v2/triplos_indirectos.json').read_text(encoding='utf-8'))
                item['intermedio'] = datos
                n = len(datos['triplos'])
                enlaces = datos['indirectos'] == list(range(n))
                for i, t in enumerate(datos['triplos']):
                    if t['op'] in ('JMP', 'JMPF'):
                        enlaces &= isinstance(t['arg2'], int) and 0 <= t['arg2'] <= n
                    for arg in (t['arg1'], t['arg2']):
                        if isinstance(arg, str) and arg.startswith('['):
                            enlaces &= 0 <= int(arg[1:-1]) < i
                item['referencias_validas'] = enlaces
                try:
                    observado = ejecutar_triplos(datos) if esperado is not None else 'compilación'
                    tac = (carpeta/'codigo3D/output_v2/codigo_tres_direcciones.txt').read_text(encoding='utf-8')
                    item['codigo_tres_direcciones'] = tac
                    if esperado is not None:
                        item['resultado_tres_direcciones'] = ejecutar_tres_direcciones(tac)
                        enlaces &= item['resultado_tres_direcciones'] == esperado
                    item.update(esperado=esperado, observado=observado,
                                cumple=enlaces and (esperado is None or observado == esperado))
                except Exception as e:
                    item.update(esperado=esperado, observado=str(e), cumple=False)
            resultados.append(item)
            return item

        correr('Fuente actual del usuario', (ROOT/'progfte.txt').read_text(encoding='utf-8-sig'))
        for nombre, expr, valor in [('Precedencia','7+8/8',8),
                                    ('Paréntesis','(7+8)*2',30),
                                    ('Resta asociativa','8-3-1',4),
                                    ('División asociativa','24/3/2',4)]:
            correr(nombre, programa('ent x;',f'x={expr}; imprimir(x);'), [valor])
        correr('Copia entre variables', programa('ent x,y;','x=7; y=x; imprimir(y);'),[7])
        for valor in (2, 8):
            correr(f'Si sino x={valor}', programa('ent x;',f'x={valor}; si (x>5) entonces imprimir("si"); sino imprimir("no"); fin imprimir("fin");'),
                   ['si' if valor>5 else 'no','fin'])
            correr(f'Si sin sino x={valor}', programa('ent x;',f'x={valor}; si (x>5) entonces imprimir("si"); fin imprimir("fin");'),
                   (['si'] if valor>5 else [])+['fin'])
        for x,y in [(0,0),(0,2),(2,0),(2,2)]:
            correr(f'Anidamiento {x},{y}', programa('ent x,y;',f'x={x};y={y};si(x>1) entonces si(y>1) entonces imprimir("A"); sino imprimir("B"); fin sino imprimir("C"); fin imprimir("fin");'),
                   [('A' if y>1 else 'B') if x>1 else 'C','fin'])
        correr('Igualdad de cadenas',programa('', 'si("a"=="a") entonces imprimir("igual"); sino imprimir("distinto"); fin'),['igual'])
        correr('Inicialización entera', programa('ent x=7;','imprimir(x);'), [7])
        correr('Inicialización cadena', programa('cad texto="hola";','imprimir(texto);'), ['hola'])
        correr('Inicialización booleana', programa('bool activo=verdadero;','si(activo==verdadero) entonces imprimir("si"); fin'), ['si'])
        correr('Ejemplo unario del PDF', programa('ent a,b,c;','b=2;c=3;a=b*-c+b*-c;imprimir(a);'), [-12])
        for nombre, expr, esperado in [('Unario agrupado', '-(2+3)*4', -20),
                                       ('Unario repetido', '--3', 3),
                                       ('Resta y unario', '2--3', 5),
                                       ('Divisor negativo', '8/-2', -4)]:
            correr(nombre, programa('ent x;', f'x={expr};imprimir(x);'), [esperado])
        correr('Negar cadena', programa('', 'imprimir(-"a");'), rechazo='semántico')
        correr('Negar booleano', programa('', 'imprimir(-verdadero);'), rechazo='semántico')
        correr('Negar ID no declarado', programa('', 'imprimir(-z);'), rechazo='semántico')
        correr('Inicialización copiada', programa('ent x=7,y=x;', 'imprimir(y);'), [7])
        correr('Inicializador y posterior asignación', programa('ent x=7;', 'x=9;imprimir(x);'), [9])
        correr('Variable T0 sin colisión temporal', programa('ent T0=3;', 'T0=T0+1;imprimir(T0);'), [4])
        correr('Bloqueo léxico', programa('', '@'), rechazo='léxico')
        correr('Bloqueo sintáctico', programa('ent x;', 'x=;'), rechazo='sintáctico')
        correr('Bloqueo semántico', programa('ent x;', 'x="a";'), rechazo='semántico')
        correr('Salida válida antes de error',programa('', 'imprimir("anterior");'),['anterior'])
        ruta = carpeta/'codigo3D/output_v2/triplos_indirectos.json'
        previo = ruta.read_bytes()
        correr('Error después de éxito',programa('', '@'),rechazo='léxico')
        resultados.append(dict(caso='Invalidar intermedio después de fallo',
                               esperado='salida anterior eliminada o invalidada',
                               observado='salida anterior permanece idéntica' if ruta.read_bytes()==previo else 'modificada',
                               cumple=ruta.read_bytes()!=previo))
        (carpeta/'progfte.txt').write_text(programa('', 'imprimir("externo");'), encoding='utf-8')
        proceso = subprocess.run(['cmd.exe', '/d', '/c', str(carpeta/'compilar_todo_v2.bat')],
                                 cwd=ROOT, env=env, capture_output=True, timeout=20)
        datos = json.loads(ruta.read_text(encoding='utf-8'))
        resultados.append(dict(caso='Batch desde otra carpeta', cumple=proceso.returncode==0
                               and ejecutar_triplos(datos)==['externo']))
    assert hashes == {str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in originales}
    informe=dict(total=len(resultados),cumplen=sum(r['cumple'] for r in resultados),
                 archivos_originales_intactos=True,resultados=resultados)
    (OUT/'resultados_v2.json').write_text(json.dumps(informe,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f"{informe['cumplen']}/{informe['total']} comprobaciones satisfactorias")
    for r in resultados:
        if not r['cumple']:
            print(r['caso'],r.get('observado',r.get('errores')))


if __name__ == '__main__':
    main()
