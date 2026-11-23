"""Ejecuta la cadena V2 y luego optimiza; invalida resultados si falla una fase."""
import argparse
from pathlib import Path
import subprocess
import sys

RAIZ=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(RAIZ))
from optimizador.Optimizador import invalidar


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--fuente',type=Path,default=RAIZ/'progfte.txt')
    cli.add_argument('--salida',type=Path,default=RAIZ/'optimizador/output')
    cli.add_argument('--intermedio',type=Path,default=RAIZ/'codigo3D/output_v2')
    cli.add_argument('--sin-reduccion-fuerza',action='store_true')
    args=cli.parse_args()
    for campo in ('fuente','salida','intermedio'):
        ruta=getattr(args,campo)
        if not ruta.is_absolute():
            setattr(args,campo,RAIZ/ruta)
    invalidar(args.salida,'No hay optimización válida de esta compilación.')
    p=subprocess.run([sys.executable,'-B',str(RAIZ/'codigo3D/Codigo_triplos_indirectos_v2.py'),
                      '--fuente',str(args.fuente),'--salida',str(args.intermedio)],
                     capture_output=True,text=True,encoding='utf-8')
    if p.returncode:
        if p.stdout:
            print(p.stdout,end='')
        if p.stderr:
            print(p.stderr,end='',file=sys.stderr)
        return p.returncode
    comando=[sys.executable,'-B',str(RAIZ/'optimizador/Optimizador.py'),
             '--entrada',str(args.intermedio/'triplos_indirectos.json'),'--salida',str(args.salida)]
    if args.sin_reduccion_fuerza:
        comando.append('--sin-reduccion-fuerza')
    return subprocess.run(comando).returncode


if __name__=='__main__':
    raise SystemExit(main())
