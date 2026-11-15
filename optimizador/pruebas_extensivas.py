"""Pruebas reproducibles: AST, triplos originales, optimizados y texto de tres direcciones."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import random
import re
import shlex
import sys
import time

RAIZ=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(RAIZ))
from codigo3D.Codigo_triplos_indirectos_v2 import compilar,GeneradorTriplosIndirectosV2
from optimizador.Optimizador import optimizar,triplos,tres_direcciones,leer_triplos
from optimizador.pruebas_optimizador import ejecutar,programa


def operar(op,x,y=None):
    if op=='NEG': return -x
    if op=='MAS': return x+y
    if op=='MENOS': return x-y
    if op=='MUL': return x*y
    if op=='DIV': return x//y
    if op=='MAYOR': return x>y
    if op=='MENOR': return x<y
    if op=='IGUAL': return x==y
    raise AssertionError(op)


def interpretar_ast(ast,entradas):
    memoria,eventos={},[]
    entradas=iter(entradas)
    def v(s):
        if s.startswith('"'):return s[1:-1]
        if s in ('verdadero','falso'):return s=='verdadero'
        if s.lstrip('-').isdigit():return int(s)
        if s not in memoria:raise LookupError(s)
        return memoria[s]
    def expresion(n):
        t=n['tipo']
        if t in ('numero','cadena','bool'):return v(n['valor'])
        if t=='id':return v(n['nombre'])
        if t=='factor':return expresion(n['hijo'])
        if t=='unario':return -expresion(n['hijo'])
        h=n['hijos'];x=expresion(h[0])
        for i in range(1,len(h),2):x=operar(h[i],x,expresion(h[i+1]))
        return x
    def sentencias(ss):
        for s in ss:
            t=s['tipo']
            if t=='asignacion':memoria[s['variable']]=expresion(s['expresion'])
            elif t=='leer':
                eventos.append(('leer',s['variable']));memoria[s['variable']]=next(entradas)
            elif t=='imprimir':eventos.append(('imprimir',expresion(s['expresion'])))
            elif t=='si':sentencias(s['entonces'] if expresion(s['condicion']) else s['sino'])
    try:
        for d in ast['declaraciones']:
            if d.get('valor') is not None:memoria[d['nombre']]=v(d['valor'])
        sentencias(ast['sentencias'])
    except (ZeroDivisionError,LookupError,StopIteration) as e:
        eventos.append(('error',type(e).__name__,str(e)))
    return eventos


def interpretar_texto(texto,entradas):
    lineas=[s.strip() for s in texto.splitlines() if s.strip()]
    etiquetas={s[:-1]:i for i,s in enumerate(lineas) if re.fullmatch(r'L\d+:',s)}
    memoria,eventos={},[];entradas=iter(entradas)
    def v(s):
        if s.startswith('"'):return s[1:-1]
        if s in ('verdadero','falso'):return s=='verdadero'
        if s.lstrip('-').isdigit():return int(s)
        if s not in memoria:raise LookupError(s)
        return memoria[s]
    pc=0;pasos=0
    try:
        while pc<len(lineas):
            pasos+=1
            assert pasos<=len(lineas)+1,'Salto cíclico inesperado'
            s=lineas[pc];p=shlex.split(s,posix=False)
            if s in {k+':' for k in etiquetas}:pc+=1;continue
            if p[0]=='fin':break
            if p[0]=='goto':pc=etiquetas[p[1]];continue
            if p[0]=='ifFalse':
                if not v(p[1]):pc=etiquetas[p[3]];continue
            elif p[0]=='leer':eventos.append(('leer',p[1]));memoria[p[1]]=next(entradas)
            elif p[0]=='imprimir':eventos.append(('imprimir',v(p[1])))
            elif len(p)==3 and p[1]=='=':
                memoria[p[0]]=-v(p[2][1:]) if p[2].startswith('-') else v(p[2])
            elif len(p)==5 and p[1]=='=':
                op={'+':'MAS','-':'MENOS','*':'MUL','/':'DIV','>':'MAYOR','<':'MENOR','==':'IGUAL'}[p[3]]
                memoria[p[0]]=operar(op,v(p[2]),v(p[4]))
            else:raise AssertionError(s)
            pc+=1
    except (ZeroDivisionError,LookupError,StopIteration) as e:
        eventos.append(('error',type(e).__name__,str(e)))
    return eventos


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--aleatorios',type=int,default=5000)
    args=cli.parse_args()
    inicio=time.perf_counter();rng=random.Random(6142026)
    registros=[];fallos=[];contador=0
    protegido=RAIZ/'progfte.txt';hash_antes=hashlib.sha256(protegido.read_bytes()).hexdigest()
    def comprobar(nombre,fuente,entradas_lista):
        nonlocal contador
        r=compilar(fuente)
        assert r['exito'],(nombre,r['errores'],fuente)
        g=GeneradorTriplosIndirectosV2();g.generar(r['ast'])
        original=dict(exito=True,indirectos=g.indirectos,
                      triplos=[dict(indice=i,op=o,arg1=a,arg2=b) for i,(o,a,b) in enumerate(g.triplos)])
        for fuerza in (False,True):
            try:
                opt=optimizar(original,fuerza);salida=triplos(opt['instrucciones'])
                leer_triplos(salida)  # Validar índices, referencias, operaciones y destinos.
                texto=tres_direcciones(opt['instrucciones'])
                segunda=triplos(optimizar(salida,fuerza)['instrucciones'])
                for entradas in entradas_lista:
                    contador+=1
                    esperado=interpretar_ast(r['ast'],entradas)
                    observados=[ejecutar(original,entradas),ejecutar(salida,entradas),
                                interpretar_texto(texto,entradas),ejecutar(segunda,entradas)]
                    bien=all(e==esperado for e in observados)
                    registro=dict(caso=nombre,fuerza=fuerza,entradas=entradas,cumple=bien,
                                  optimizacion_equivalente=all(e==observados[0] for e in observados[1:]),
                                  generacion_equivalente_ast=observados[0]==esperado,
                                  antes=len(original['triplos']),despues=len(salida['triplos']))
                    registros.append(registro)
                    if not bien:fallos.append(dict(**registro,fuente=fuente,esperado=esperado,observados=observados))
            except Exception as e:
                contador+=1
                registro=dict(caso=nombre,fuerza=fuerza,cumple=False,
                              optimizacion_equivalente=False,generacion_equivalente_ast=False,error=repr(e))
                registros.append(registro);fallos.append(dict(**registro,fuente=fuente))
    # Todos los pares pequeños, especialmente signos y divisores cero.
    for op in ('+','-','*','/'):
        for a,b in itertools.product(range(-4,5),repeat=2):
            comprobar(f'Aritmética {a}{op}{b}',programa('ent x;',f'x=({a}){op}({b});imprimir(x);'),[[]])
    for cuerpo in [
        'x=y;x=2;imprimir(x);',
        'x=x;imprimir("fin");',
        'x=0*y;imprimir("fin");',
        'x=0/y;imprimir("fin");',
        'x=y-y;imprimir("fin");',
        'imprimir("primero");x=1/0;leer(y);',
        'si(1>2) entonces x=1/0; sino imprimir("bien"); fin',
        'si(1<2) entonces imprimir("bien"); sino imprimir(y); fin',
        'leer(x);si(x>0) entonces y=3; fin x=y+0;imprimir(x);',
        'leer(x);y=x;si(x>0) entonces leer(x); sino x=7; fin imprimir(y);imprimir(x);',
        'leer(x);y=x+1;si(x>0) entonces z=x+1; sino z=9; fin imprimir(y);imprimir(z);',
        'leer(x);y=x*2;leer(x);z=x*2;imprimir(y);imprimir(z);',
    ]:
        comprobar('Borde '+cuerpo,programa('ent x,y,z;',cuerpo),[[],[-2],[0],[3,7],[3,0]])
    for cadena in ('','Hola mundo','[0]','verdadero','fin','goto L1','x = 2','/* hola */','áéñ'):
        comprobar('Cadena '+cadena,programa(f'cad x="{cadena}",y;',
            'y=x;leer(x);imprimir(y);imprimir(x);si(y==x) entonces imprimir("igual"); sino imprimir("distinto"); fin'),[[cadena],['otro']])
    comprobar('Booleanos',programa('bool a,b;',
        'leer(a);b=a;leer(a);si(a==b) entonces imprimir(a); sino imprimir(b); fin'),
        [list(x) for x in itertools.product((False,True),repeat=2)])
    # Números de gran magnitud dentro del límite de conversión de Python.
    for cantidad in (20,100,500):
        comprobar('Entero grande '+str(cantidad),programa('ent x;',f'x={"9"*cantidad}*2;imprimir(x);'),[[]])
    def expr(profundidad=0):
        if profundidad>=2 or rng.random()<.45:return rng.choice(['a','b','c','0','1','2','3'])
        if rng.random()<.2:return '-('+expr(profundidad+1)+')'
        return '('+expr(profundidad+1)+rng.choice(['+','-','*','/'])+expr(profundidad+1)+')'
    def bloque(profundidad=0):
        lista=[]
        for _ in range(rng.randint(2,5)):
            opcion=rng.random();v=rng.choice(['a','b','c'])
            if opcion<.24 and profundidad<3:
                condicion=expr()+rng.choice(['>','<','=='])+expr()
                sino=' sino '+bloque(profundidad+1) if rng.random()<.7 else ''
                lista.append('si('+condicion+') entonces '+bloque(profundidad+1)+sino+' fin')
            elif opcion<.4:lista.append(f'leer({v});')
            elif opcion<.55:lista.append(f'imprimir({expr()});')
            else:lista.append(f'{v}={expr()};')
        return ' '.join(lista)
    for i in range(args.aleatorios):
        decl='ent a,b=2,c=3;' if i%3 else 'ent a,b,c;'
        fuente=programa(decl,'leer(a); '+bloque()+' imprimir(a);imprimir(b);imprimir(c);')
        entradas=[[-3]*25,[0]*25,[rng.randint(-6,6) for _ in range(25)]]
        comprobar(f'Aleatorio semilla 6142026 caso {i}',fuente,entradas)
        if i%250==0:print(f'{i}/{args.aleatorios} aleatorios; fallos {len(fallos)}',flush=True)
    informe=dict(total=contador,aprobadas=sum(r['cumple'] for r in registros),
                 optimizacion_equivalente=sum(r['optimizacion_equivalente'] for r in registros),
                 generacion_equivalente_ast=sum(r['generacion_equivalente_ast'] for r in registros),
                 segundos=round(time.perf_counter()-inicio,2),semilla=6142026,
                 programas_aleatorios=args.aleatorios,
                 fuente_usuario_intacta=hash_antes==hashlib.sha256(protegido.read_bytes()).hexdigest(),
                 fallos=fallos,pruebas=registros)
    ruta=Path(__file__).parent/'resultados_extensivos.json'
    ruta.write_text(json.dumps(informe,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f"RESULTADO {informe['aprobadas']}/{contador}; {informe['segundos']} segundos")
    print(f"Optimización equivalente: {informe['optimizacion_equivalente']}/{contador}")
    print('Detalles de diferencias en resultados_extensivos.json')
    return int(bool(fallos))


if __name__=='__main__':raise SystemExit(main())
