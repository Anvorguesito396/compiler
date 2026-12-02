"""Pruebas automáticas para GeneradorCodigoObjeto_v2.py y rutinas_8086.txt.

Verifica:
1. Que el .asm de V2 NO contenga definiciones PROC ni datos _rt_* embebidos (solo la traducción
   limpia de los triplos optimizados).
2. Que al pegar las secciones de rutinas_8086.txt (o de rutinas_usadas.txt) en los puntos
   indicados de codigo_objeto.asm, el programa resultante ensambla en 8086 puro y produce
   exactamente la misma ejecución que los triplos optimizados.
"""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from codigo3D.Codigo_triplos_indirectos_v2 import compilar, GeneradorTriplosIndirectosV2
from optimizador.Optimizador import optimizar, triplos as a_triplos
from Codigo_Objeto.GeneradorCodigoObjeto_v2 import (
    RUTA_RUTINAS_TXT,
    cargar_biblioteca_rutinas,
    generar_codigo_objeto_v2,
)
from Codigo_Objeto.pruebas_codigo_objeto import Simulador8086, ejecutar_referencia_16bit, programa


def unir_asm_con_rutinas_txt(asm_limpio, rutinas_usadas_txt):
    """Simula el copiado manual del usuario pegando .DATA y .CODE desde rutinas_usadas.txt."""
    partes = rutinas_usadas_txt.split('; 2) Pegar después de MAIN ENDP y antes de END MAIN en codigo_objeto.asm:')
    assert len(partes) == 2, 'Formato inesperado en rutinas_usadas.txt'
    bloque_data = '\n'.join(
        l for l in partes[0].splitlines()
        if l.strip() and not l.strip().startswith(';')
    )
    bloque_code = '\n'.join(
        l for l in partes[1].splitlines()
        if not l.strip().startswith('; (No se requieren')
    ).strip()

    ensamblado = asm_limpio.replace(
        '    ; [Pegar aquí las variables auxiliares .DATA de rutinas_usadas.txt]',
        bloque_data,
    )
    ensamblado = re.sub(
        r'; \[Pegar aquí los procedimientos de rutinas_usadas\.txt:[^\n]*\]',
        bloque_code,
        ensamblado,
    )
    return ensamblado


def verificar_consistencia_costos(gen):
    """Comprueba que la suma de todos los subcostos coincida exactamente con el costo total."""
    c = gen['costos']
    tm = c['total_codigo_objeto']
    cats = c['subcostos_por_categoria']
    bloques = c['subcostos_por_triplo']
    mem = c['subcostos_memoria']

    for campo in ('instrucciones', 'costo_dragon', 'bytes_8086', 'ciclos_8086'):
        assert sum(x[campo] for x in cats) == tm[campo], f'Descuadre en categorías para {campo}'
        assert sum(x[campo] for x in bloques) == tm[campo], f'Descuadre en bloques/triplos para {campo}'

    assert mem['variables_bytes'] + mem['temporales_bytes'] + mem['literales_cadena_bytes'] == mem['total_data_programa_bytes']
    assert tm['bytes_8086'] + mem['total_data_programa_bytes'] + mem['stack_bytes'] == mem['total_imagen_programa_bytes']
    assert 'COSTO TOTAL (Libro del Dragón)' in gen['costos_txt']


def verificar_asm_limpio(asm_texto):
    """Comprueba que el .asm de V2 solo tenga MAIN PROC y ningún _RT_* PROC ni _rt_* en .DATA."""
    procs = re.findall(r'^([A-Za-z_][A-Za-z0-9_]*)\s+PROC\b', asm_texto, flags=re.MULTILINE)
    assert procs == ['MAIN'], f'El .asm de V2 no debe incluir PROCs auxiliares: {procs}'
    datos_rt = re.findall(r'^\s*(_rt_[A-Za-z0-9_]*)\s+(?:DB|DW)\b', asm_texto, flags=re.MULTILINE)
    assert not datos_rt, f'El .asm de V2 no debe incluir datos auxiliares _rt_*: {datos_rt}'


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')

    resultados = []

    def registrar(nombre, ok, detalle=''):
        resultados.append(dict(caso=nombre, cumple=bool(ok), detalle=detalle))
        if not ok:
            print(f'[FALLO] {nombre}: {detalle}')

    # 1. Verificar que rutinas_8086.txt contiene las 5 variables .DATA y los 10 procedimientos
    datos_lib, procs_lib = cargar_biblioteca_rutinas(RUTA_RUTINAS_TXT)
    registrar(
        'Biblioteca externa rutinas_8086.txt completa',
        len(datos_lib) == 5 and len(procs_lib) == 10,
        f'datos={list(datos_lib)} procs={list(procs_lib)}',
    )

    # 2. Probar triplos_optimizados.json actual en V2
    datos_opt = json.loads((RAIZ / 'optimizador/output/triplos_optimizados.json').read_text(encoding='utf-8-sig'))
    gen_actual = generar_codigo_objeto_v2(datos_opt)
    verificar_asm_limpio(gen_actual['asm'])
    verificar_consistencia_costos(gen_actual)
    asm_unido = unir_asm_con_rutinas_txt(gen_actual['asm'], gen_actual['rutinas_usadas_txt'])
    eje_actual = Simulador8086(asm_unido).ejecutar(('3', 'Hola V2'))
    esperado = ['44', '192', 'Hola V2', 'Error en tiempo de ejecucion: division entre cero']
    registrar(
        'V2 sobre optimizador/output/triplos_optimizados.json + pegado de rutinas_usadas.txt',
        eje_actual['codigo_salida'] == 1 and eje_actual['lineas'] == esperado,
        f'obtenido={eje_actual}',
    )

    # 3. Casos completos (sin rutinas necesarias y con todos los tipos)
    casos = [
        ('Programa puro sin E/S (0 rutinas requeridas)', programa('ent x=2, y=5, z;', 'z = x * y + 3;'), (), 0),
        ('Aritmética, cadenas y booleanos', programa('ent x; cad s="ok"; bool b=verdadero;', 'leer(x); imprimir(x*2); imprimir(s); imprimir(b);'), ('21',), 0),
        ('progfte1.txt completo (Ana, 3, verdadero)', (RAIZ / 'progfte1.txt').read_text(encoding='utf-8-sig'), ('Ana', '3', 'verdadero'), 0),
        ('progfte1.txt completo (Luis, 0, falso)', (RAIZ / 'progfte1.txt').read_text(encoding='utf-8-sig'), ('Luis', '0', 'falso'), 0),
    ]
    for nombre, fuente, ent, exit_esp in casos:
        r = compilar(fuente)
        assert r['exito'], r['errores']
        g = GeneradorTriplosIndirectosV2()
        g.generar(r['ast'])
        orig = dict(
            exito=True,
            indirectos=g.indirectos,
            triplos=[dict(indice=i, op=o, arg1=a, arg2=b) for i, (o, a, b) in enumerate(g.triplos)],
        )
        opt = optimizar(orig, reducir_fuerza=True)
        t_opt = a_triplos(opt['instrucciones'])
        ref = ejecutar_referencia_16bit(t_opt, r['tabla_simbolos'], ent)
        gen = generar_codigo_objeto_v2(t_opt, tabla_simbolos=r['tabla_simbolos'])
        verificar_asm_limpio(gen['asm'])
        verificar_consistencia_costos(gen)
        unido = unir_asm_con_rutinas_txt(gen['asm'], gen['rutinas_usadas_txt'])
        eje = Simulador8086(unido).ejecutar(ent)
        registrar(
            nombre,
            eje['codigo_salida'] == exit_esp and eje['lineas'] == ref['lineas'],
            f'ref={ref} asm={eje}',
        )

    # 4. Pipeline CompilarObjeto_v2.py (éxito con progfte1.txt e invalidación con progfte2.txt)
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        p_ok = subprocess.run(
            [sys.executable, '-X', 'utf8', '-B', str(RAIZ / 'Codigo_Objeto/CompilarObjeto_v2.py'),
             '--fuente', str(RAIZ / 'progfte1.txt'),
             '--intermedio', str(tmp / 'inter'),
             '--optimizado', str(tmp / 'opt'),
             '--salida', str(tmp / 'obj_v2')],
            capture_output=True, text=True, encoding='utf-8',
        )
        asm_v2 = (tmp / 'obj_v2/codigo_objeto.asm').read_text(encoding='utf-8')
        rut_v2 = (tmp / 'obj_v2/rutinas_usadas.txt').read_text(encoding='utf-8')
        verificar_asm_limpio(asm_v2)
        sim_ok = Simulador8086(unir_asm_con_rutinas_txt(asm_v2, rut_v2)).ejecutar(('Ana', '4', 'verdadero'))
        registrar(
            'Pipeline CompilarObjeto_v2.py con progfte1.txt',
            p_ok.returncode == 0 and sim_ok['codigo_salida'] == 0,
            f'rc={p_ok.returncode}',
        )

        p_err = subprocess.run(
            [sys.executable, '-X', 'utf8', '-B', str(RAIZ / 'Codigo_Objeto/CompilarObjeto_v2.py'),
             '--fuente', str(RAIZ / 'progfte2.txt'),
             '--intermedio', str(tmp / 'inter'),
             '--optimizado', str(tmp / 'opt'),
             '--salida', str(tmp / 'obj_v2')],
            capture_output=True, text=True, encoding='utf-8',
        )
        rep_err = json.loads((tmp / 'obj_v2/codigo_objeto.json').read_text(encoding='utf-8'))
        registrar(
            'Invalidación V2 con progfte2.txt',
            p_err.returncode != 0 and rep_err['exito'] is False,
            f'rc={p_err.returncode}',
        )

    aprobadas = sum(1 for r in resultados if r['cumple'])
    print(f'Pruebas código objeto 8086 V2: {aprobadas}/{len(resultados)} aprobadas.')
    return 0 if aprobadas == len(resultados) else 1


if __name__ == '__main__':
    raise SystemExit(main())
