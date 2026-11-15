"""Prueba una copia exacta del batch y analizadores, sin tocar el fuente del usuario."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent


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
    originales = [ROOT/'progfte.txt', ROOT/'compilar_todo.bat',
                  *list((ROOT/'entrega').glob('*.py')),
                  ROOT/'codigo3D/Codigo_triplos_indirectos.py']
    hashes = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in originales}
    with tempfile.TemporaryDirectory(prefix='revision-intermedio-') as tmp:
        carpeta = Path(tmp)
        shutil.copy2(ROOT/'compilar_todo.bat', carpeta/'compilar_todo.bat')
        for sub in ('entrega', 'codigo3D'):
            (carpeta/sub).mkdir()
            for p in (ROOT/sub).glob('*.py'):
                shutil.copy2(p, carpeta/sub/p.name)

        def correr(nombre, fuente, esperado=None, rechazo=None):
            (carpeta/'progfte.txt').write_text(fuente, encoding='utf-8')
            p = subprocess.run(['cmd.exe', '/d', '/c', 'compilar_todo.bat'],
                               cwd=carpeta, env=env, capture_output=True,
                               encoding='utf-8', errors='replace', timeout=20)
            sem = json.loads((carpeta/'entrega/output/progfte.sem.json').read_text(encoding='utf-8'))
            item = dict(caso=nombre, fuente=fuente, retorno=p.returncode,
                        fase=sem['fase'], errores=sem['errores'], consola=p.stdout+p.stderr)
            if rechazo:
                item.update(esperado='rechazo '+rechazo,
                            cumple=p.returncode != 0 and sem['fase'] == rechazo)
            elif p.returncode:
                item.update(esperado=esperado, cumple=False)
            else:
                datos = json.loads((carpeta/'codigo3D/output/triplos_indirectos.json').read_text(encoding='utf-8'))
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
        correr('Bloqueo léxico', programa('', '@'), rechazo='léxico')
        correr('Bloqueo sintáctico', programa('ent x;', 'x=;'), rechazo='sintáctico')
        correr('Bloqueo semántico', programa('ent x;', 'x="a";'), rechazo='semántico')
        correr('Salida válida antes de error',programa('', 'imprimir("anterior");'),['anterior'])
        ruta = carpeta/'codigo3D/output/triplos_indirectos.json'
        previo = ruta.read_bytes()
        correr('Error después de éxito',programa('', '@'),rechazo='léxico')
        resultados.append(dict(caso='Invalidar intermedio después de fallo',
                               esperado='salida anterior eliminada o invalidada',
                               observado='salida anterior permanece idéntica' if ruta.read_bytes()==previo else 'modificada',
                               cumple=ruta.read_bytes()!=previo))
    assert hashes == {str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in originales}
    informe=dict(total=len(resultados),cumplen=sum(r['cumple'] for r in resultados),
                 archivos_originales_intactos=True,resultados=resultados)
    (OUT/'resultados.json').write_text(json.dumps(informe,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f"{informe['cumplen']}/{informe['total']} comprobaciones satisfactorias")
    for r in resultados:
        if not r['cumple']:
            print(r['caso'],r.get('observado',r.get('errores')))


if __name__ == '__main__':
    main()
