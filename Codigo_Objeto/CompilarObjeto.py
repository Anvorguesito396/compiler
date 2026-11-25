"""Ejecuta la cadena completa: análisis V2 -> código 3D -> optimizador -> código objeto 8086."""
import argparse
from pathlib import Path
import subprocess
import sys

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from optimizador.Optimizador import invalidar as invalidar_optimizador
from Codigo_Objeto.GeneradorCodigoObjeto import invalidar as invalidar_objeto


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--fuente', type=Path, default=RAIZ / 'progfte.txt')
    cli.add_argument('--intermedio', type=Path, default=RAIZ / 'codigo3D/output_v2')
    cli.add_argument('--optimizado', type=Path, default=RAIZ / 'optimizador/output')
    cli.add_argument('--salida', type=Path, default=RAIZ / 'Codigo_Objeto/output')
    cli.add_argument('--sin-reduccion-fuerza', action='store_true')
    args = cli.parse_args()

    for campo in ('fuente', 'intermedio', 'optimizado', 'salida'):
        ruta = getattr(args, campo)
        if not ruta.is_absolute():
            setattr(args, campo, RAIZ / ruta)

    invalidar_optimizador(args.optimizado, 'No hay optimización válida de esta compilación.')
    invalidar_objeto(args.salida, 'No hay código objeto válido de esta compilación.')

    # 1. Análisis léxico, sintáctico, semántico y triplos indirectos V2
    p1 = subprocess.run(
        [sys.executable, '-X', 'utf8', '-B', str(RAIZ / 'codigo3D/Codigo_triplos_indirectos_v2.py'),
         '--fuente', str(args.fuente), '--salida', str(args.intermedio)],
        capture_output=True, text=True, encoding='utf-8',
    )
    if p1.returncode:
        if p1.stdout:
            print(p1.stdout, end='')
        if p1.stderr:
            print(p1.stderr, end='', file=sys.stderr)
        return p1.returncode

    # 2. Optimización de código intermedio
    cmd_opt = [
        sys.executable, '-X', 'utf8', '-B', str(RAIZ / 'optimizador/Optimizador.py'),
        '--entrada', str(args.intermedio / 'triplos_indirectos.json'),
        '--salida', str(args.optimizado),
    ]
    if args.sin_reduccion_fuerza:
        cmd_opt.append('--sin-reduccion-fuerza')
    p2 = subprocess.run(cmd_opt, capture_output=True, text=True, encoding='utf-8')
    if p2.returncode:
        if p2.stdout:
            print(p2.stdout, end='')
        if p2.stderr:
            print(p2.stderr, end='', file=sys.stderr)
        return p2.returncode

    # 3. Generación de código objeto 8086 a partir de triplos_optimizados.json
    cmd_obj = [
        sys.executable, '-X', 'utf8', '-B', str(RAIZ / 'Codigo_Objeto/GeneradorCodigoObjeto.py'),
        '--entrada', str(args.optimizado / 'triplos_optimizados.json'),
        '--simbolos', str(args.intermedio / 'analisis.json'),
        '--salida', str(args.salida),
    ]
    return subprocess.run(cmd_obj).returncode


if __name__ == '__main__':
    raise SystemExit(main())
