"""Reduce contraejemplos encontrados sin modificar el optimizador."""
import copy
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from codigo3D.Codigo_triplos_indirectos_v2 import compilar,GeneradorTriplosIndirectosV2
from optimizador.Optimizador import optimizar,triplos,tres_direcciones
from optimizador.pruebas_optimizador import ejecutar


def datos(ast):
    g=GeneradorTriplosIndirectosV2();g.generar(ast)
    return dict(exito=True,indirectos=g.indirectos,triplos=[dict(indice=i,op=o,arg1=a,arg2=b) for i,(o,a,b) in enumerate(g.triplos)])


def bloques(ast):
    def visitar(ss):
        yield ss
        for s in ss:
            if s['tipo']=='si':
                yield from visitar(s['entonces']);yield from visitar(s['sino'])
    return list(visitar(ast['sentencias']))


def expr(n):
    t=n['tipo']
    if t in ('numero','cadena','bool'):return n['valor']
    if t=='id':return n['nombre']
    if t=='factor':return expr(n['hijo'])
    if t=='unario':return '-('+expr(n['hijo'])+')'
    ops=dict(MAS='+',MENOS='-',MUL='*',DIV='/',MAYOR='>',MENOR='<',IGUAL='==')
    return '('+' '.join(expr(x) if isinstance(x,dict) else ops[x] for x in n['hijos'])+')'


def fuente(ast):
    def ss(lista,tab='    '):
        lineas=[]
        for s in lista:
            t=s['tipo']
            if t=='asignacion':lineas.append(tab+s['variable']+' = '+expr(s['expresion'])+';')
            elif t=='leer':lineas.append(tab+'leer('+s['variable']+');')
            elif t=='imprimir':lineas.append(tab+'imprimir('+expr(s['expresion'])+');')
            else:
                # condicion ya contiene paréntesis.
                lineas.append(tab+'si '+expr(s['condicion'])+' entonces')
                lineas+=ss(s['entonces'],tab+'    ')
                if s['sino']:lineas.append(tab+'sino');lineas+=ss(s['sino'],tab+'    ')
                lineas.append(tab+'fin')
        return lineas
    decl=[f"    {d['tipo_dato']} {d['nombre']}"+(f" = {d['valor']}" if d['valor'] is not None else '')+';' for d in ast['declaraciones']]
    return '\n'.join(['programa reproduccion','declarar',*decl,'inicio',*ss(ast['sentencias']),'fin'])


def main():
    informe=json.loads((ROOT/'optimizador/resultados_extensivos.json').read_text(encoding='utf-8'))
    fallos={f['caso']:f for f in informe['fallos'] if not f['optimizacion_equivalente']}
    salida=ROOT/'optimizador/contraejemplos';salida.mkdir(exist_ok=True)
    for nombre,f in fallos.items():
        ast=compilar(f['fuente'])['ast'];entradas=f['entradas']
        def falla(a):
            try:
                d=datos(a);op=triplos(optimizar(d,False)['instrucciones'])
                return ejecutar(d,entradas)!=ejecutar(op,entradas)
            except Exception:return False
        cambio=True
        while cambio:
            cambio=False
            for bi,ss in enumerate(bloques(ast)):
                for i in range(len(ss)):
                    candidato=copy.deepcopy(ast);del bloques(candidato)[bi][i]
                    if falla(candidato):ast=candidato;cambio=True;break
                if cambio:break
        texto=fuente(ast)
        nuevo=compilar(texto)
        assert nuevo['exito'] and falla(nuevo['ast'])
        numero=nombre.split()[-1];d=datos(nuevo['ast']);op=optimizar(d,False)
        (salida/f'caso_{numero}.txt').write_text(texto,encoding='utf-8')
        (salida/f'caso_{numero}.json').write_text(json.dumps(dict(entradas=entradas,original=ejecutar(d,entradas),optimizado=ejecutar(triplos(op['instrucciones']),entradas),codigo_optimizado=tres_direcciones(op['instrucciones'])),ensure_ascii=False,indent=2),encoding='utf-8')
        print(numero,texto,ejecutar(d,entradas),ejecutar(triplos(op['instrucciones']),entradas),sep='\n')


if __name__=='__main__':main()
