"""Optimización de triplos para el lenguaje sin ciclos del proyecto.

Flujo de valores hacia adelante, expresiones disponibles, variables vivas hacia
atrás y mirilla. Mantiene instrucciones que pueden fallar y todas las E/S.
"""
import argparse
import copy
import json
from pathlib import Path
import re
import sys

RAIZ = Path(__file__).resolve().parents[1]
BINARIOS = {'MAS', 'MENOS', 'MUL', 'DIV', 'MAYOR', 'MENOR', 'IGUAL'}
CALCULOS = BINARIOS | {'NEG', 'COPIA'}
CONMUTATIVOS = {'MAS', 'MUL', 'IGUAL'}


def literal(s):
    if not isinstance(s, str):
        return False
    return bool(re.fullmatch(r'-?[0-9]+|verdadero|falso|"[^"\r\n]*"', s))


def valor(s):
    if s.startswith('"'):
        return s[1:-1]
    if s in ('verdadero', 'falso'):
        return s == 'verdadero'
    return int(s)


def calcular(op, a, b=''):
    x = valor(a)
    if op == 'COPIA':
        return a
    if op == 'NEG':
        if type(x) is not int:
            raise ValueError('NEG requiere entero')
        resultado = -x
    else:
        y = valor(b)
        if op != 'IGUAL' and (type(x) is not int or type(y) is not int):
            raise ValueError('Operación no entera')
        resultado = {'MAS': lambda:x+y, 'MENOS':lambda:x-y, 'MUL':lambda:x*y,
                     'DIV':lambda:x//y, 'MAYOR':lambda:x>y, 'MENOR':lambda:x<y,
                     'IGUAL':lambda:type(x)==type(y) and x==y}[op]()
    if type(resultado) is bool:
        return 'verdadero' if resultado else 'falso'
    return str(resultado)


def usos(ins):
    campos = ('a', 'b') if ins['op'] in BINARIOS else ('a',) if ins['op'] in {'NEG','COPIA','=','IMPRIMIR','JMPF'} else ()
    return [ins[k] for k in campos]


def sucesores(i, ins, n):
    if ins['op'] == 'JMP':
        return [ins['salto']]
    if ins['op'] == 'JMPF':
        return list(dict.fromkeys([i+1, ins['salto']]))
    return [i+1]


def leer_triplos(datos):
    if not isinstance(datos,dict) or datos.get('exito') is not True:
        raise ValueError('Se requiere código intermedio con exito=true de la V2.')
    ts = datos.get('triplos')
    if not isinstance(ts, list) or datos.get('indirectos') != list(range(len(ts))):
        raise ValueError('Tabla de punteros no soportada; se espera la salida directa de V2.')
    resultado = []
    for i, t in enumerate(ts):
        op, a, b = t.get('op'), t.get('arg1'), t.get('arg2')
        if t.get('indice') != i or op not in CALCULOS | {'=', 'LEER','IMPRIMIR','JMP','JMPF'}:
            raise ValueError(f'Triplo inválido en {i}')
        ins = dict(op=op, a='', b='', dest=None, salto=None, origen=i)
        def operando(s):
            if not isinstance(s, str):
                raise ValueError('Operando no textual')
            if re.fullmatch(r'\[[0-9]+\]', s):
                j = int(s[1:-1])
                if not 0 <= j < i or ts[j]['op'] not in CALCULOS:
                    raise ValueError('Referencia temporal inválida')
                return '@'+str(j)
            if not literal(s) and not re.fullmatch(r'[A-Za-z][A-Za-z0-9]*', s):
                raise ValueError('Operando inválido: '+s)
            return s
        if op in BINARIOS:
            ins.update(a=operando(a), b=operando(b), dest='@'+str(i))
        elif op in {'NEG','COPIA'}:
            ins.update(a=operando(a), dest='@'+str(i))
        elif op == '=':
            if not isinstance(b,str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9]*', b):
                raise ValueError('Destino inválido')
            ins.update(a=operando(a), dest=b)
        elif op == 'LEER':
            if not isinstance(a,str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9]*', a):
                raise ValueError('Destino de lectura inválido')
            ins['dest'] = a
        elif op == 'IMPRIMIR':
            ins['a'] = operando(a)
        else:
            if type(b) is not int or not i < b <= len(ts):
                raise ValueError('Esta versión admite saltos hacia adelante; no ciclos.')
            ins['salto'] = b
            if op == 'JMPF':
                ins['a'] = operando(a)
        resultado.append(ins)
    return resultado


def interseccion(mapas):
    if not mapas:
        return {}
    return {k:v for k,v in mapas[0].items() if all(m.get(k)==v for m in mapas[1:])}


def compactar(instrucciones, conservar):
    # Un salto a una instrucción eliminada apunta a la siguiente conservada.
    n = len(instrucciones)
    mapa = {n:len(conservar)}
    nuevo_indice = len(conservar)
    for i in range(n-1,-1,-1):
        if i in conservar:
            nuevo_indice -= 1
        mapa[i] = nuevo_indice
    salida = []
    for i in sorted(conservar):
        ins = copy.deepcopy(instrucciones[i])
        if ins['salto'] is not None:
            ins['salto'] = mapa[ins['salto']]
        salida.append(ins)
    return salida


def optimizar(datos, reducir_fuerza=True):
    instrucciones = leer_triplos(datos)
    originales = copy.deepcopy(instrucciones)
    cambios = []
    # Cada pasada solo simplifica o elimina instrucciones; límite defensivo.
    for pasada in range(1, len(originales)*3+10):
        antes = copy.deepcopy(instrucciones)
        n = len(instrucciones)
        entradas = [[] for _ in range(n+1)]
        entradas[0] = [({}, {})]
        seguros, alcanzables = set(), set()
        for i, ins in enumerate(instrucciones):
            if not entradas[i]:
                continue
            alcanzables.add(i)
            env = interseccion([e for e,a in entradas[i]])
            disponibles = interseccion([a for e,a in entradas[i]])
            anterior = copy.deepcopy(ins)
            def numero(s):
                return ('const',s) if literal(s) else env.get(s, ('desconocido',s))
            def reemplazar(s):
                v = numero(s)
                if v[0]=='const':
                    return v[1]
                candidatos = [k for k,t in env.items() if t==v]
                # Conservar la variable escrita si sigue vigente; si no, preferir
                # otra variable con el mismo valor (t = x en lugar de t = t14) y
                # al final el temporal más antiguo.
                if s in candidatos and not s.startswith('@'):
                    return s
                return min(candidatos, key=lambda k:(1,int(k[1:]),'') if k.startswith('@') else (0,0,k)) if candidatos else s
            if ins['op'] in BINARIOS:
                ins['a'],ins['b'] = reemplazar(ins['a']),reemplazar(ins['b'])
            elif ins['op'] in {'NEG','COPIA','=','JMPF'}:
                ins['a'] = reemplazar(ins['a'])
            elif ins['op'] == 'IMPRIMIR' and ins['a'].startswith('@'):
                # Las impresiones conservan la variable escrita en el fuente;
                # solo un temporal se sustituye por su representante.
                ins['a'] = reemplazar(ins['a'])
            op,a,b = ins['op'],ins['a'],ins['b']
            if op in CALCULOS and all(literal(s) for s in usos(ins)):
                try:
                    ins.update(op='COPIA', a=calcular(op,a,b), b='')
                except (ZeroDivisionError, ValueError):
                    pass  # Conservar la operación y su posible error en ejecución.
            elif op in BINARIOS:
                reemplazo = None
                if (op in {'MAS','MENOS'} and b=='0') or (op in {'MUL','DIV'} and b=='1'):
                    reemplazo = a
                elif (op=='MAS' and a=='0') or (op=='MUL' and a=='1'):
                    reemplazo = b
                if reemplazo is not None:
                    ins.update(op='COPIA', a=reemplazo, b='')
                elif reducir_fuerza and op=='MUL' and (a=='2' or b=='2'):
                    oper = b if a=='2' else a
                    ins.update(op='MAS', a=oper, b=oper)
            if ins['op'] in BINARIOS | {'NEG'}:
                operandos = [numero(s) for s in usos(ins)]
                if ins['op'] in CONMUTATIVOS:
                    # u = v: a+b equivale a b+a y a*b a b*a; se normaliza el orden.
                    operandos.sort(key=repr)
                clave = (ins['op'], *operandos)
                if clave in disponibles and disponibles[clave] in env:
                    ins.update(op='COPIA', a=disponibles[clave], b='')
                else:
                    disponibles[clave] = ins['dest']
            if ins['op'] == 'JMPF' and ins['a'] in ('verdadero','falso'):
                if ins['a']=='falso':
                    ins.update(op='JMP',a='')
                else:
                    ins.update(op='NOP',a='',salto=None)
            # Se evalúa sobre la instrucción ya simplificada: una copia de un
            # cálculo disponible es segura aunque el cálculo original no lo sea.
            seguro = all(literal(s) or s in env for s in usos(ins))
            if ins['op'] == 'DIV':
                seguro &= literal(ins['b']) and type(valor(ins['b'])) is int and valor(ins['b'])!=0
            if ins['dest']:
                v = numero(ins['a']) if ins['op'] in {'COPIA','='} else ('def',i)
                # Copiar un desconocido no convierte el origen en inicializado.
                env[ins['dest']] = ('def',i) if v[0]=='desconocido' else v
            if seguro and ins['op'] in CALCULOS | {'='}:
                seguros.add(i)
            if ins != anterior:
                cambios.append(dict(pasada=pasada, origen=ins['origen'],
                                    tecnica='valores, expresiones disponibles o mirilla',
                                    antes=anterior, despues=copy.deepcopy(ins)))
            for s in sucesores(i,ins,n):
                entradas[s].append((env.copy(), disponibles.copy()))
        # Variables vivas: unión de sucesores y transferencia uso U (salida - def).
        vivos = [set() for _ in range(n+1)]
        conservar = set()
        for i in range(n-1,-1,-1):
            if i not in alcanzables:
                cambios.append(dict(pasada=pasada,origen=instrucciones[i]['origen'],tecnica='inalcanzable'))
                continue
            ins = instrucciones[i]
            salida = set().union(*(vivos[s] for s in sucesores(i,ins,n)))
            quitar = ins['op']=='NOP' or (i in seguros and ins['dest'] not in salida
                                          and ins['dest'].startswith('@'))
            # Las asignaciones a variables del programa (x = t14) se conservan;
            # solo se eliminan temporales sin uso.
            if ins['op']=='JMP' and ins['salto']==i+1:
                quitar = True
            if quitar:
                vivos[i]=salida
                cambios.append(dict(pasada=pasada,origen=ins['origen'],tecnica='código muerto o salto redundante'))
            else:
                conservar.add(i)
                vivos[i]=(salida-{ins['dest']}) | {s for s in usos(ins) if not literal(s)}
        instrucciones = compactar(instrucciones,conservar)
        # Mirilla: salto a salto, sin cruzar efectos observables.
        for ins in instrucciones:
            if ins['salto'] is not None:
                destino = ins['salto']
                while destino < len(instrucciones) and instrucciones[destino]['op']=='JMP':
                    destino = instrucciones[destino]['salto']
                ins['salto'] = destino
        if instrucciones == antes:
            break
    else:
        raise ValueError('La optimización no convergió')
    return dict(exito=True,instrucciones=instrucciones,
                resumen=dict(antes=len(originales),despues=len(instrucciones),pasadas=pasada,
                             reduccion_por_fuerza=reducir_fuerza),cambios=cambios,
                contrato='Preservar E/S y errores; memoria final no observada; división entera //.')


def tres_direcciones(ins):
    simbolos=dict(MAS='+',MENOS='-',MUL='*',DIV='/',MAYOR='>',MENOR='<',IGUAL='==')
    reservados={t['dest'] for t in ins if t['dest'] and not t['dest'].startswith('@')}
    for instruccion in ins:
        reservados.update(s for s in usos(instruccion)
                          if isinstance(s,str) and not s.startswith('@') and not literal(s))
    temporales={}
    for instruccion in ins:
        destino=instruccion['dest']
        if destino and destino.startswith('@') and destino not in temporales:
            base='t'+destino[1:]
            nombre=base
            sufijo=1
            while nombre in reservados:
                nombre=f'{base}x{sufijo}'
                sufijo+=1
            temporales[destino]=nombre
            reservados.add(nombre)
    def nombre(s):
        return temporales.get(s,s)
    destinos={i['salto'] for i in ins if i['salto'] is not None}
    texto=[]
    for i,t in enumerate(ins):
        if i in destinos:
            texto.append(f'L{i}:')
        op,a,b,d=t['op'],nombre(t['a']),nombre(t['b']),nombre(t['dest'])
        if op in BINARIOS: linea=f'{d} = {a} {simbolos[op]} {b}'
        elif op=='NEG': linea=f'{d} = -{a}'
        elif op in {'=','COPIA'}: linea=f'{d} = {a}'
        elif op=='LEER': linea=f'leer {d}'
        elif op=='IMPRIMIR': linea=f'imprimir {a}'
        elif op=='JMP': linea=f'goto L{t["salto"]}'
        else: linea=f'ifFalse {a} goto L{t["salto"]}'
        texto.append('    '+linea)
    return '\n'.join(texto+[f'L{len(ins)}:', '    fin'])+'\n'


def codigo_numerado(texto):
    lineas=texto.rstrip('\n').splitlines()
    ancho=len(str(len(lineas)))
    datos=[dict(linea=i,codigo=linea.strip()) for i,linea in enumerate(lineas,1)]
    numerado='\n'.join(f'{i:>{ancho}} | {linea}' for i,linea in enumerate(lineas,1))+'\n'
    return numerado,datos


def triplos(ins):
    mapa={t['dest']:i for i,t in enumerate(ins) if t['dest'] and t['dest'].startswith('@')}
    def ref(s):
        return f'[{mapa[s]}]' if isinstance(s,str) and s.startswith('@') else s
    salida=[]
    for i,t in enumerate(ins):
        op,a,b=t['op'],ref(t['a']),ref(t['b'])
        if op=='=': b=t['dest']
        elif op=='LEER': a=t['dest']
        elif op in {'JMP','JMPF'}: b=t['salto']
        salida.append(dict(indice=i,op=op,arg1=a,arg2=b))
    return dict(exito=True,tipo='triplos_indirectos',indirectos=list(range(len(ins))),triplos=salida)


def tabla_triplos(datos):
    filas=[f"{'instrucción':<15}{'op':<10}{'arg1':<15}{'arg2':<15}", '-'*55]
    for triplo in datos['triplos']:
        indice,op,a,b=triplo['indice'],triplo['op'],triplo['arg1'],triplo['arg2']
        if op == '=':
            a,b=b,a
        a=re.sub(r'\[([0-9]+)\]',r'(\1)',str(a))
        b=re.sub(r'\[([0-9]+)\]',r'(\1)',str(b))
        if op in {'JMP','JMPF'}:
            b=f'({b})'
        filas.append(f'{f"({indice})":<15}{op:<10}{str(a):<15}{str(b):<15}')
    indice=len(datos['triplos'])
    filas.append(f'{f"({indice})":<15}{"FIN":<10}{"":<15}{"":<15}')
    return '\n'.join(filas)+'\n'


def invalidar(carpeta, mensaje):
    carpeta.mkdir(parents=True,exist_ok=True)
    for nombre in ('optimizacion.json','triplos_optimizados.json','codigo_optimizado.json'):
        (carpeta/nombre).write_text(json.dumps(dict(exito=False,error=mensaje)),encoding='utf-8')
    (carpeta/'codigo_optimizado.txt').write_text(mensaje+'\n',encoding='utf-8')
    (carpeta/'triplos_optimizados.txt').write_text(mensaje+'\n',encoding='utf-8')


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--entrada',type=Path,default=RAIZ/'codigo3D/output_v2/triplos_indirectos.json')
    cli.add_argument('--salida',type=Path,default=Path(__file__).parent/'output')
    cli.add_argument('--sin-reduccion-fuerza',action='store_true')
    args=cli.parse_args()
    entrada=args.entrada if args.entrada.is_absolute() else RAIZ/args.entrada
    salida=args.salida if args.salida.is_absolute() else RAIZ/args.salida
    try:
        datos=json.loads(entrada.read_text(encoding='utf-8-sig'))
        invalidar(salida,'Optimización pendiente')
        r=optimizar(datos,not args.sin_reduccion_fuerza)
        triplos_salida=triplos(r['instrucciones'])
        codigo,codigo_lineas=codigo_numerado(tres_direcciones(r['instrucciones']))
        (salida/'optimizacion.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
        (salida/'triplos_optimizados.json').write_text(json.dumps(triplos_salida,ensure_ascii=False,indent=2),encoding='utf-8')
        (salida/'triplos_optimizados.txt').write_text(tabla_triplos(triplos_salida),encoding='utf-8')
        (salida/'codigo_optimizado.txt').write_text(codigo,encoding='utf-8')
        (salida/'codigo_optimizado.json').write_text(json.dumps(
            dict(exito=True,total_lineas=len(codigo_lineas),codigo_optimizado=codigo_lineas),
            ensure_ascii=False,indent=2),encoding='utf-8')
        print(tabla_triplos(triplos_salida),end='')
        print('\n=== CÓDIGO OPTIMIZADO ===')
        print(codigo,end='')
        print(f"Instrucciones: {r['resumen']['antes']} -> {r['resumen']['despues']}")
        return 0
    except (OSError,ValueError,TypeError,KeyError,IndexError) as e:
        invalidar(salida,str(e))
        print(f'Error: {e}')
        return 1


if __name__=='__main__':
    raise SystemExit(main())
