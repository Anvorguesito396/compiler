"""Pruebas diferenciales de E/S, errores, control y representación exportada."""
import json
from pathlib import Path
import random
import sys

RAIZ=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(RAIZ))
from codigo3D.Codigo_triplos_indirectos_v2 import compilar, GeneradorTriplosIndirectosV2
from optimizador.Optimizador import optimizar, triplos, tres_direcciones
from pruebas_codigo_intermedio.verificar_v2 import ejecutar_tres_direcciones


def ejecutar(datos, entradas):
    memoria,temporales,eventos={}, {}, []
    lecturas=iter(entradas)
    def valor(s):
        if s.startswith('['): return temporales[int(s[1:-1])]
        if s.startswith('"'): return s[1:-1]
        if s in ('verdadero','falso'): return s=='verdadero'
        if s.lstrip('-').isdigit(): return int(s)
        if s not in memoria: raise LookupError(s)
        return memoria[s]
    ts=datos['triplos']; pc=0
    try:
        while pc<len(ts):
            t=ts[pc];op,a,b=t['op'],t['arg1'],t['arg2']
            if op=='=': memoria[b]=valor(a)
            elif op=='COPIA': temporales[pc]=valor(a)
            elif op=='NEG': temporales[pc]=-valor(a)
            elif op=='LEER':
                eventos.append(('leer',a))
                memoria[a]=next(lecturas)
            elif op=='IMPRIMIR': eventos.append(('imprimir',valor(a)))
            elif op=='JMP': pc=b;continue
            elif op=='JMPF':
                if not valor(a): pc=b;continue
            else:
                x,y=valor(a),valor(b)
                temporales[pc]={'MAS':lambda:x+y,'MENOS':lambda:x-y,'MUL':lambda:x*y,
                               'DIV':lambda:x//y,'MAYOR':lambda:x>y,'MENOR':lambda:x<y,
                               'IGUAL':lambda:x==y}[op]()
            pc+=1
    except (ZeroDivisionError,LookupError,StopIteration) as e:
        eventos.append(('error',type(e).__name__,str(e)))
    return eventos


def programa(decl,cuerpo):
    return f'programa p declarar {decl} inicio {cuerpo} fin'


def main():
    resultados=[]
    def caso(nombre,fuente,entradas=(),esperado=None):
        r=compilar(fuente)
        assert r['exito'],r['errores']
        g=GeneradorTriplosIndirectosV2();g.generar(r['ast'])
        original=dict(exito=True,indirectos=g.indirectos,triplos=[dict(indice=i,op=o,arg1=a,arg2=b) for i,(o,a,b) in enumerate(g.triplos)])
        for fuerza in (False,True):
            opt=optimizar(original,fuerza); exportado=triplos(opt['instrucciones'])
            antes,despues=ejecutar(original,entradas),ejecutar(exportado,entradas)
            bien=antes==despues and (esperado is None or antes==esperado)
            # La representación se puede optimizar otra vez sin alterar resultados.
            otra=optimizar(exportado,fuerza)
            bien &= despues==ejecutar(triplos(otra['instrucciones']),entradas)
            if not entradas and all(e[0]=='imprimir' for e in despues):
                bien &= ejecutar_tres_direcciones(tres_direcciones(opt['instrucciones']))==[e[1] for e in despues]
            resultados.append(dict(caso=nombre,reduccion_fuerza=fuerza,cumple=bool(bien),
                                   antes=len(original['triplos']),despues=len(exportado['triplos']),
                                   eventos_originales=antes,eventos_optimizados=despues))
    casos=[
        ('Referencias y asignación V2','ent x;','x=8*5-4;imprimir(x);',(),[('imprimir',36)]),
        ('Constantes','ent x;','x=7+8/8;x=x+8;imprimir(x);',(),[('imprimir',16)]),
        ('Copias con redefinición','ent x=2,y;','y=x;x=3;imprimir(y);imprimir(x);',(),None),
        ('Expresiones disponibles','ent x,a,b;','leer(x);a=x+3;b=x+3;imprimir(a);imprimir(b);',(4,),None),
        ('Lectura invalida copia','ent x,a;','leer(x);a=x;leer(x);imprimir(a);imprimir(x);',(4,9),None),
        ('CSE invalida por asignación','ent x,a,b;','leer(x);a=x+3;x=x+1;b=x+3;imprimir(a);imprimir(b);',(4,),None),
        ('CSE invalida por lectura','ent x,a,b;','leer(x);a=x+3;leer(x);b=x+3;imprimir(a);imprimir(b);',(4,7),None),
        ('División por cero muerta','ent x;','imprimir("antes");x=1/0;imprimir("despues");',(),None),
        ('División variable por cero','ent x,y;','leer(x);y=1/x;imprimir("fin");',(0,),None),
        ('Identidad no oculta ID sin valor','ent x,y;','y=x+0;imprimir("fin");',(),None),
        ('Multiplicar por cero no oculta ID','ent x,y;','y=x*0;',(),None),
        ('División negativa','ent x;','x=-7/2;imprimir(x);',(),[('imprimir',-4)]),
        ('Cadena literal con sintaxis','cad x="a + b";','imprimir(x);',(),[('imprimir','a + b')]),
        ('Unario del PDF','ent a,b=2,c=3;','a=b*-c+b*-c;imprimir(a);',(),[('imprimir',-12)]),
        ('Copias encadenadas','ent x,y,z;','leer(x);y=x;z=y;x=9;y=8;imprimir(z);',(7,),None),
        ('Igualdad booleana','bool x=verdadero;','si(x==verdadero) entonces imprimir("si"); sino imprimir("no"); fin',(),None),
        ('Temporal congelado','ent x=2;','x=x+(x*3);imprimir(x);',(),[('imprimir',8)]),
        ('Suma conmutativa u=v','ent x,t,y,z;','leer(y);leer(z);x=y+z;t=z+y;imprimir(x);imprimir(t);',(3,4),None),
        ('Multiplicación conmutativa u=v','ent x,t,y,z;','leer(y);leer(z);x=y*z;t=z*y;imprimir(x);imprimir(t);',(3,4),None),
        ('Resta no conmutativa','ent x,t,y,z;','leer(y);leer(z);x=y-z;t=z-y;imprimir(x);imprimir(t);',(3,4),None),
        ('Conmutativa sin valor','ent x,t,y,z;','x=y+z;t=z+y;imprimir(\"fin\");',(),None),
    ]
    for nombre,d,c,e,esperado in casos: caso(nombre,programa(d,c),e,esperado)
    for x in (-3,0,2,9):
        caso('Ramas distintas',programa('ent x,y;', 'leer(x);si(x>0) entonces y=1; sino y=2; fin imprimir(y);'),(x,))
        caso('Ramas iguales',programa('ent x,y;', 'leer(x);si(x>0) entonces y=3; sino y=3; fin imprimir(y+1);'),(x,))
        caso('Definición parcial',programa('ent x,y;', 'leer(x);si(x>0) entonces y=3; fin imprimir(y);'),(x,))
        caso('Comparaciones anidadas',programa('ent x;', 'leer(x);si(x>0) entonces si(x<5) entonces imprimir("medio"); sino imprimir("alto"); fin sino imprimir("bajo"); fin imprimir(x);'),(x,))
        caso('CSE entre bloques',programa('ent x,a,b;', 'leer(x);a=x+3;si(x>0) entonces imprimir(a); fin b=x+3;imprimir(b);'),(x,))
    rng=random.Random(20261114)
    for i in range(200):
        cuerpo=['leer(a);']
        for j in range(10):
            v=rng.choice(['a','b','c'])
            x=rng.choice(['a','b','c','0','1','2','3'])
            y=rng.choice(['a','b','c','0','1','2','3'])
            op=rng.choice(['+','-','*','/'])
            if j%4==0:
                cuerpo.append(f'si(a>{rng.randint(-3,3)}) entonces {v}={x}{op}{y}; sino {v}={rng.randint(0,5)}; fin')
            else: cuerpo.append(f'{v}={x}{op}{y};')
            if j%3==0: cuerpo.append(f'imprimir({v});')
        cuerpo.append('imprimir(a);imprimir(b);imprimir(c);')
        caso(f'Aleatorio {i}',programa('ent a,b=2,c=3;',' '.join(cuerpo)),(rng.randint(-4,4),))
    for x in (-2,0,4,9):
        caso('Fuente del usuario', (RAIZ/'progfte.txt').read_text(encoding='utf-8-sig'),(x,'hola'))
    informe=dict(total=len(resultados),aprobadas=sum(t['cumple'] for t in resultados),pruebas=resultados)
    (Path(__file__).parent/'resultados_pruebas.json').write_text(json.dumps(informe,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f"{informe['aprobadas']}/{informe['total']}")
    fallos=[t for t in resultados if not t['cumple']]
    print(json.dumps(fallos[:5],ensure_ascii=False))
    return int(bool(fallos))


if __name__=='__main__':
    raise SystemExit(main())

