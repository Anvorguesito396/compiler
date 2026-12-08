"""Generador de código objeto 8086 - Versión 2 (código objeto limpio sin rutinas embebidas).

Traduce los triplos optimizados en JSON (optimizador/output/triplos_optimizados.json)
únicamente al código objeto directo del programa (.MODEL SMALL, .STACK, .DATA del programa
y MAIN PROC .. MAIN ENDP), manteniendo todas las rutinas auxiliares de E/S y cadenas fuera
del programa en Codigo_Objeto/rutinas_8086.txt (y extrayendo en output_v2/rutinas_usadas.txt
las que requiere el programa por si se desean copiar manualmente en EMU8086/MASM/TASM).
"""
import argparse
import json
from pathlib import Path
import re
import sys

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from Codigo_Objeto.GeneradorCodigoObjeto import (
    TAM_CADENA,
    cargar_simbolos,
    describir_triplo,
    es_booleano,
    es_cadena,
    es_entero,
    es_referencia,
    formatear_db_cadena,
    formatear_inmediato_entero,
    inferir_tipos,
    numerar_codigo,
    validar_triplos,
)
from Codigo_Objeto.CostosCodigoObjeto import analizar_costos_objeto, formatear_reporte_costos_txt

RUTA_RUTINAS_TXT = Path(__file__).resolve().parent / 'rutinas_8086.txt'
macros = "macros.inc"
libreria = "libreria.inc"
_POSICIONAR_MARGEN_IZQ = (
    '    MOV AH, 03h',
    '    XOR BH, BH',
    '    INT 10h',
    '    POSICIONAR DH, 2',
)

ORDEN_RUTINAS = [
    '_RT_PRINT_NL',
    '_RT_PRINT_STR',
    '_RT_PRINT_INT',
    '_RT_PRINT_BOOL',
    '_RT_COPY_STR',
    '_RT_CMP_STR',
    '_RT_READ_STR',
    '_RT_READ_INT',
    '_RT_READ_BOOL',
    '_RT_ERR_DIV0',
]


def cargar_biblioteca_rutinas(ruta_txt=RUTA_RUTINAS_TXT):
    """Lee Codigo_Objeto/rutinas_8086.txt y separa declaraciones .DATA y bloques PROC."""
    texto = Path(ruta_txt).read_text(encoding='utf-8-sig')
    m_data = re.search(
        r'; >>> INICIO BLOQUE \.DATA <<<\s*(.*?)\s*; >>> FIN BLOQUE \.DATA <<<',
        texto,
        flags=re.DOTALL,
    )
    m_code = re.search(
        r'; >>> INICIO BLOQUE \.CODE <<<\s*(.*?)\s*; >>> FIN BLOQUE \.CODE <<<',
        texto,
        flags=re.DOTALL,
    )
    if not m_data or not m_code:
        raise ValueError(f'Formato inválido en el archivo externo de rutinas: {ruta_txt}')

    datos_por_nombre = {}
    for linea in m_data.group(1).splitlines():
        limpia = linea.strip()
        if not limpia or limpia.startswith(';'):
            continue
        nombre = limpia.split()[0]
        datos_por_nombre[nombre] = '    ' + limpia

    procs_por_nombre = {}
    for m_proc in re.finditer(
        r'^([A-Za-z_][A-Za-z0-9_]*)\s+PROC\b.*?^\1\s+ENDP\b',
        m_code.group(1),
        flags=re.MULTILINE | re.DOTALL,
    ):
        procs_por_nombre[m_proc.group(1)] = m_proc.group(0)

    return datos_por_nombre, procs_por_nombre


def construir_txt_rutinas_usadas(rutinas_usadas, ruta_txt=RUTA_RUTINAS_TXT):
    """Construye un .txt listo para copiar/pegar con solo las rutinas usadas por el .asm."""
    datos_lib, procs_lib = cargar_biblioteca_rutinas(ruta_txt)

    datos_req = []
    if '_RT_PRINT_BOOL' in rutinas_usadas or '_RT_READ_BOOL' in rutinas_usadas:
        datos_req.append('_rt_str_true')
    if '_RT_PRINT_BOOL' in rutinas_usadas:
        datos_req.append('_rt_str_false')
    if '_RT_ERR_DIV0' in rutinas_usadas:
        datos_req.append('_rt_msg_div0')
    if rutinas_usadas & {'_RT_READ_INT', '_RT_READ_STR', '_RT_READ_BOOL'}:
        datos_req.append('_rt_inbuf')
    if '_RT_READ_BOOL' in rutinas_usadas:
        datos_req.append('_rt_boolbuf')

    lineas = [
        '; =========================================================================',
        '; Rutinas externas utilizadas por codigo_objeto.asm (extraídas de rutinas_8086.txt)',
        '; =========================================================================',
        '',
        '; 1) Pegar al final de la sección .DATA en codigo_objeto.asm:',
    ]
    if datos_req:
        for d in datos_req:
            lineas.append(datos_lib[d])
    else:
        lineas.append('    ; (No se requieren variables auxiliares en .DATA)')

    lineas.extend([
        '',
        '; 2) Pegar después de MAIN ENDP y antes de END MAIN en codigo_objeto.asm:',
        '',
    ])
    bloques_proc = [procs_lib[nombre] for nombre in ORDEN_RUTINAS if nombre in rutinas_usadas]
    if bloques_proc:
        lineas.append('\n\n'.join(bloques_proc))
    else:
        lineas.append('; (No se requieren procedimientos auxiliares en .CODE)')

    return '\n'.join(lineas) + '\n'


class GeneradorCodigoObjeto8086V2:
    """Genera únicamente el .asm traducido de los triplos (sin rutinas embebidas)."""

    def __init__(self, ruta_rutinas_txt=RUTA_RUTINAS_TXT):
        self.ruta_rutinas_txt = Path(ruta_rutinas_txt)
        self.variables_asm = {}
        self.temporales_asm = {}
        self.cadenas_literal = {}
        self.orden_cadenas = []
        self.rutinas = set()
        self.tipos = {}
        self.advertencias = []

    def _asignar_nombres_variables(self, variables):
        usados_ci = set()
        for var in variables:
            base = f'var_{var}'
            candidato = base
            sufijo = 1
            while candidato.lower() in usados_ci:
                candidato = f'{base}_{sufijo}'
                sufijo += 1
            self.variables_asm[var] = candidato
            usados_ci.add(candidato.lower())

    def _registrar_cadena(self, literal_con_comillas):
        contenido = literal_con_comillas[1:-1]
        if contenido not in self.cadenas_literal:
            etiqueta = f'str_{len(self.orden_cadenas)}'
            self.cadenas_literal[contenido] = etiqueta
            self.orden_cadenas.append((etiqueta, contenido))
        return self.cadenas_literal[contenido]

    def _tipo(self, opnd):
        if es_entero(opnd):
            return 'ent'
        if es_booleano(opnd):
            return 'bool'
        if es_cadena(opnd):
            return 'cad'
        return self.tipos[opnd]

    def _valor_escalar_asm(self, opnd):
        if es_entero(opnd):
            return formatear_inmediato_entero(int(opnd))
        if es_booleano(opnd):
            return '1' if opnd == 'verdadero' else '0'
        if es_referencia(opnd):
            return self.temporales_asm[opnd]
        return self.variables_asm[opnd]

    def _direccion_cadena_asm(self, opnd):
        if es_cadena(opnd):
            return self._registrar_cadena(opnd)
        if es_referencia(opnd):
            return self.temporales_asm[opnd]
        return self.variables_asm[opnd]

    def _requerir_rutina(self, nombre):
        self.rutinas.add(nombre)
        dependencias = {
            '_RT_PRINT_BOOL': {'_RT_PRINT_STR'},
            '_RT_READ_STR': {'_RT_PRINT_NL'},
            '_RT_READ_INT': {'_RT_PRINT_NL'},
            '_RT_READ_BOOL': {'_RT_READ_STR', '_RT_CMP_STR', '_RT_PRINT_NL'},
            '_RT_ERR_DIV0': {'_RT_PRINT_STR', '_RT_PRINT_NL'},
        }
        for dep in dependencias.get(nombre, ()):
            self._requerir_rutina(dep)

    def generar(self, datos, tabla_simbolos=None):
        # Verificar que el archivo externo de rutinas exista y sea válido.
        _, procs_lib = cargar_biblioteca_rutinas(self.ruta_rutinas_txt)

        triplos = validar_triplos(datos)
        tipos, variables, temporales, advertencias = inferir_tipos(triplos, tabla_simbolos)
        self.tipos = tipos
        self.advertencias = advertencias
        self.variables_asm.clear()
        self.temporales_asm.clear()
        self.cadenas_literal.clear()
        self.orden_cadenas.clear()
        self.rutinas.clear()

        self._asignar_nombres_variables(variables)
        for tmp in temporales:
            idx = int(tmp[1:-1])
            self.temporales_asm[tmp] = f'tmp_{idx}'

        destinos_salto = {t['arg2'] for t in triplos if t['op'] in {'JMP', 'JMPF'}}
        etiqueta_fin = f'L{len(triplos)}'

        cuerpo = []
        for t in triplos:
            i, op, a, b = t['indice'], t['op'], t['arg1'], t['arg2']
            if i in destinos_salto:
                cuerpo.append(f'L{i}:')
            cuerpo.append(f'    ; [{i}] {describir_triplo(t)}')

            if op == 'MAS':
                cuerpo.extend([
                    f'    MOV AX, {self._valor_escalar_asm(a)}',
                    f'    ADD AX, {self._valor_escalar_asm(b)}',
                    f'    MOV {self.temporales_asm[f"[{i}]"]}, AX',
                ])
            elif op == 'MENOS':
                cuerpo.extend([
                    f'    MOV AX, {self._valor_escalar_asm(a)}',
                    f'    SUB AX, {self._valor_escalar_asm(b)}',
                    f'    MOV {self.temporales_asm[f"[{i}]"]}, AX',
                ])
            elif op == 'MUL':
                cuerpo.extend([
                    f'    MOV AX, {self._valor_escalar_asm(a)}',
                    f'    MOV BX, {self._valor_escalar_asm(b)}',
                    '    IMUL BX',
                    f'    MOV {self.temporales_asm[f"[{i}]"]}, AX',
                ])
            elif op == 'DIV':
                cuerpo.extend([
                    f'    MOV AX, {self._valor_escalar_asm(a)}',
                    '    CWD',
                    f'    MOV BX, {self._valor_escalar_asm(b)}',
                ])
                if not (es_entero(b) and int(b) != 0):
                    self._requerir_rutina('_RT_ERR_DIV0')
                    cuerpo.extend([
                        '    CMP BX, 0',
                        f'    JNE _DIV_OK_{i}',
                        '    CALL _RT_ERR_DIV0',
                        f'_DIV_OK_{i}:',
                    ])
                cuerpo.extend([
                    '    IDIV BX',
                    f'    MOV {self.temporales_asm[f"[{i}]"]}, AX',
                ])
            elif op == 'NEG':
                cuerpo.extend([
                    f'    MOV AX, {self._valor_escalar_asm(a)}',
                    '    NEG AX',
                    f'    MOV {self.temporales_asm[f"[{i}]"]}, AX',
                ])
            elif op in {'MAYOR', 'MENOR'}:
                salto = 'JG' if op == 'MAYOR' else 'JL'
                cuerpo.extend([
                    f'    MOV AX, {self._valor_escalar_asm(a)}',
                    f'    MOV BX, {self._valor_escalar_asm(b)}',
                    '    CMP AX, BX',
                    '    MOV AX, 1',
                    f'    {salto} _CMP_T_{i}',
                    '    XOR AX, AX',
                    f'_CMP_T_{i}:',
                    f'    MOV {self.temporales_asm[f"[{i}]"]}, AX',
                ])
            elif op == 'IGUAL':
                if self._tipo(a) == 'cad':
                    self._requerir_rutina('_RT_CMP_STR')
                    cuerpo.extend([
                        f'    LEA SI, {self._direccion_cadena_asm(a)}',
                        f'    LEA DI, {self._direccion_cadena_asm(b)}',
                        '    CALL _RT_CMP_STR',
                        f'    MOV {self.temporales_asm[f"[{i}]"]}, AX',
                    ])
                else:
                    cuerpo.extend([
                        f'    MOV AX, {self._valor_escalar_asm(a)}',
                        f'    MOV BX, {self._valor_escalar_asm(b)}',
                        '    CMP AX, BX',
                        '    MOV AX, 1',
                        f'    JE _CMP_T_{i}',
                        '    XOR AX, AX',
                        f'_CMP_T_{i}:',
                        f'    MOV {self.temporales_asm[f"[{i}]"]}, AX',
                    ])
            elif op == 'COPIA':
                dest = self.temporales_asm[f'[{i}]']
                if self._tipo(a) == 'cad':
                    self._requerir_rutina('_RT_COPY_STR')
                    cuerpo.extend([
                        f'    LEA SI, {self._direccion_cadena_asm(a)}',
                        f'    LEA DI, {dest}',
                        '    CALL _RT_COPY_STR',
                    ])
                else:
                    cuerpo.extend([
                        f'    MOV AX, {self._valor_escalar_asm(a)}',
                        f'    MOV {dest}, AX',
                    ])
            elif op == '=':
                dest = self.variables_asm[b]
                if self._tipo(b) == 'cad':
                    self._requerir_rutina('_RT_COPY_STR')
                    cuerpo.extend([
                        f'    LEA SI, {self._direccion_cadena_asm(a)}',
                        f'    LEA DI, {dest}',
                        '    CALL _RT_COPY_STR',
                    ])
                else:
                    cuerpo.extend([
                        f'    MOV AX, {self._valor_escalar_asm(a)}',
                        f'    MOV {dest}, AX',
                    ])
            elif op == 'IMPRIMIR':
                tipo_val = self._tipo(a)
                self._requerir_rutina('_RT_PRINT_NL')
                if tipo_val == 'ent':
                    self._requerir_rutina('_RT_PRINT_INT')
                    cuerpo.extend([
                        f'    MOV AX, {self._valor_escalar_asm(a)}',
                        '    CALL _RT_PRINT_INT',
                        '    CALL _RT_PRINT_NL',
                    ])
                elif tipo_val == 'bool':
                    self._requerir_rutina('_RT_PRINT_BOOL')
                    cuerpo.extend([
                        f'    MOV AX, {self._valor_escalar_asm(a)}',
                        '    CALL _RT_PRINT_BOOL',
                        '    CALL _RT_PRINT_NL',
                    ])
                else:
                    self._requerir_rutina('_RT_PRINT_STR')
                    cuerpo.extend([
                        f'    LEA SI, {self._direccion_cadena_asm(a)}',
                        '    CALL _RT_PRINT_STR',
                        '    CALL _RT_PRINT_NL',
                    ])
                cuerpo.extend(_POSICIONAR_MARGEN_IZQ)
            elif op == 'LEER':
                tipo_var = self._tipo(a)
                dest = self.variables_asm[a]
                if tipo_var == 'ent':
                    self._requerir_rutina('_RT_READ_INT')
                    cuerpo.extend([
                        '    CALL _RT_READ_INT',
                        f'    MOV {dest}, AX',
                    ])
                elif tipo_var == 'bool':
                    self._requerir_rutina('_RT_READ_BOOL')
                    cuerpo.extend([
                        '    CALL _RT_READ_BOOL',
                        f'    MOV {dest}, AX',
                    ])
                else:
                    self._requerir_rutina('_RT_READ_STR')
                    cuerpo.extend([
                        f'    LEA DI, {dest}',
                        '    CALL _RT_READ_STR',
                    ])
                cuerpo.extend(_POSICIONAR_MARGEN_IZQ)
            elif op == 'JMP':
                cuerpo.append(f'    JMP L{b}')
            elif op == 'JMPF':
                cuerpo.extend([
                    f'    MOV AX, {self._valor_escalar_asm(a)}',
                    '    CMP AX, 0',
                    f'    JNE _NO_JMPF_{i}',
                    f'    JMP L{b}',
                    f'_NO_JMPF_{i}:',
                ])

        cuerpo.extend([
            f'{etiqueta_fin}:',
            '    CENTRAR _ui_salir, 23',
            '    ESPERAR_ENTER',
            '    LIMPIAR_PANTALLA',
            '    ; Fin del programa (DOS INT 21h / AH=4Ch)',
            '    MOV AX, 4C00h',
            '    INT 21h',
        ])

        seccion_data = []
        tabla_datos = []

        if variables:
            seccion_data.append('    ; Variables del programa')
            for var in variables:
                etiq = self.variables_asm[var]
                tipo = self.tipos[var]
                if tipo == 'cad':
                    seccion_data.append(f'    {etiq} DB {TAM_CADENA} DUP(0)')
                    bytes_tam = TAM_CADENA
                else:
                    seccion_data.append(f'    {etiq} DW 0')
                    bytes_tam = 2
                tabla_datos.append(dict(categoria='variable', fuente=var, simbolo_asm=etiq, tipo=tipo, bytes=bytes_tam))

        if temporales:
            seccion_data.append('    ; Temporales de triplos')
            for tmp in temporales:
                etiq = self.temporales_asm[tmp]
                tipo = self.tipos[tmp]
                if tipo == 'cad':
                    seccion_data.append(f'    {etiq} DB {TAM_CADENA} DUP(0)')
                    bytes_tam = TAM_CADENA
                else:
                    seccion_data.append(f'    {etiq} DW 0')
                    bytes_tam = 2
                tabla_datos.append(dict(categoria='temporal', fuente=tmp, simbolo_asm=etiq, tipo=tipo, bytes=bytes_tam))

        if self.orden_cadenas:
            seccion_data.append('    ; Literales de cadena (ASCIIZ)')
            for etiq, contenido in self.orden_cadenas:
                lineas_db = formatear_db_cadena(contenido)
                seccion_data.append(f'    {etiq} DB {lineas_db[0]}')
                for extra in lineas_db[1:]:
                    seccion_data.append(f'          DB {extra}')
                tabla_datos.append(dict(
                    categoria='literal_cadena',
                    fuente=f'"{contenido}"',
                    simbolo_asm=etiq,
                    tipo='cad',
                    bytes=len(contenido.encode('cp850', errors='replace')) + 1,
                ))

        seccion_data.extend([
            '    ; Textos de interfaz grafica (MACROS.INC)',
            "    _ui_titulo DB 'EJECUCION DEL PROGRAMA', 0",
            "    _ui_salir DB 'Presione ENTER para salir...', 0",
        ])

        rutinas_lista = [r for r in ORDEN_RUTINAS if r in self.rutinas]
        lineas_asm = [
            '; =========================================================================',
            '; Código objeto 8086 (V2) - Traducción directa de triplos optimizados',
            '; Rutinas externas en: Codigo_Objeto/rutinas_8086.txt (y rutinas_usadas.txt)',
            '; =========================================================================',
            f'INCLUDE {macros}',
            '',
            '.MODEL SMALL',
            '.STACK 100h',
            '',
            '.DATA',
        ]
        lineas_asm.extend(seccion_data if seccion_data else ['    ; Sin variables en .DATA'])
        if rutinas_lista:
            lineas_asm.append('    ; [Pegar aquí las variables auxiliares .DATA de rutinas_usadas.txt]')
        lineas_asm.extend([
            '',
            '.CODE',
            'MAIN PROC',
            '    MOV AX, @DATA',
            '    MOV DS, AX',
            '    MOV ES, AX',
            '',
            '    ; Interfaz grafica en modo texto (MACROS.INC)',
            '    LIMPIAR_PANTALLA',
            '    MARCO',
            '    CENTRAR _ui_titulo, 1',
            '    POSICIONAR 3, 2',
            '',
        ])
        lineas_asm.extend(cuerpo)
        lineas_asm.append('MAIN ENDP')
        lineas_asm.append(f'INCLUDE {libreria}')
        if rutinas_lista:
            lineas_asm.extend([
                '',
                f'; [Pegar aquí los procedimientos de rutinas_usadas.txt: {", ".join(rutinas_lista)}]',
            ])
        lineas_asm.extend(['', 'END MAIN', ''])

        texto_asm = '\n'.join(lineas_asm)
        rutinas_txt = construir_txt_rutinas_usadas(self.rutinas, self.ruta_rutinas_txt)
        costos = analizar_costos_objeto(
            asm_texto=texto_asm,
            tabla_datos=tabla_datos,
            rutinas_requeridas=rutinas_lista,
            procs_externos=procs_lib,
        )
        costos_txt = formatear_reporte_costos_txt(costos)

        instrucciones_codigo = [
            linea.strip() for linea in cuerpo
            if linea.strip() and not linea.strip().startswith(';') and not linea.strip().endswith(':')
        ]
        etiquetas = [f'L{i}' for i in sorted(destinos_salto)]
        if etiqueta_fin not in etiquetas:
            etiquetas.append(etiqueta_fin)

        return dict(
            exito=True,
            version='v2_sin_rutinas_embebidas',
            arquitectura='8086 (MASM/TASM/EMU8086, .MODEL SMALL)',
            archivo_rutinas_externo=str(self.ruta_rutinas_txt),
            resumen=dict(
                triplos_entrada=len(triplos),
                variables=len(variables),
                temporales=len(temporales),
                literales_cadena=len(self.orden_cadenas),
                instrucciones_main=costos['total_codigo_objeto']['instrucciones'],
                total_lineas_asm=len(texto_asm.splitlines()),
                rutinas_externas_requeridas=rutinas_lista,
                costo_total_dragon=costos['total_codigo_objeto']['costo_dragon'],
                costo_total_ciclos_8086=costos['total_codigo_objeto']['ciclos_8086'],
                costo_codigo_bytes=costos['total_codigo_objeto']['bytes_8086'],
                costo_memoria_total_bytes=costos['subcostos_memoria']['total_imagen_programa_bytes'],
            ),
            costos=costos,
            tabla_datos=tabla_datos,
            etiquetas=etiquetas,
            advertencias=self.advertencias,
            asm=texto_asm,
            rutinas_usadas_txt=rutinas_txt,
            costos_txt=costos_txt,
        )


def invalidar_v2(carpeta, mensaje):
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / 'codigo_objeto.json').write_text(
        json.dumps(dict(exito=False, error=mensaje), ensure_ascii=False, indent=2),
        encoding='utf-8',
    )
    (carpeta / 'codigo_objeto.asm').write_text(f'; {mensaje}\n', encoding='utf-8')
    (carpeta / 'codigo_objeto.txt').write_text(f'{mensaje}\n', encoding='utf-8')
    (carpeta / 'rutinas_usadas.txt').write_text(f'; {mensaje}\n', encoding='utf-8')
    (carpeta / 'costos_codigo_objeto.txt').write_text(f'{mensaje}\n', encoding='utf-8')


def generar_codigo_objeto_v2(datos, tabla_simbolos=None, ruta_rutinas_txt=RUTA_RUTINAS_TXT):
    return GeneradorCodigoObjeto8086V2(ruta_rutinas_txt=ruta_rutinas_txt).generar(
        datos, tabla_simbolos=tabla_simbolos
    )


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--entrada', type=Path, default=RAIZ / 'optimizador/output/triplos_optimizados.json')
    cli.add_argument('--salida', type=Path, default=Path(__file__).parent / 'output_v2')
    cli.add_argument('--simbolos', type=Path, default=None,
                     help='Ruta opcional a analisis.json o tabla de símbolos JSON.')
    cli.add_argument('--rutinas', type=Path, default=RUTA_RUTINAS_TXT,
                     help='Archivo .txt externo con las rutinas 8086.')
    args = cli.parse_args()

    entrada = args.entrada if args.entrada.is_absolute() else RAIZ / args.entrada
    salida = args.salida if args.salida.is_absolute() else RAIZ / args.salida
    ruta_rutinas = args.rutinas if args.rutinas.is_absolute() else RAIZ / args.rutinas
    ruta_simbolos = None
    if args.simbolos is not None:
        ruta_simbolos = args.simbolos if args.simbolos.is_absolute() else RAIZ / args.simbolos

    try:
        invalidar_v2(salida, 'Generación de código objeto V2 pendiente.')
        datos = json.loads(entrada.read_text(encoding='utf-8-sig'))
        simbolos = cargar_simbolos(ruta_simbolos) if ruta_simbolos is not None else None
        resultado = generar_codigo_objeto_v2(datos, tabla_simbolos=simbolos, ruta_rutinas_txt=ruta_rutinas)

        asm_texto = resultado['asm']
        numerado, lineas_json = numerar_codigo(asm_texto)

        reporte = dict(
            exito=True,
            version=resultado['version'],
            arquitectura=resultado['arquitectura'],
            entrada=str(entrada),
            simbolos=str(ruta_simbolos) if ruta_simbolos else None,
            archivo_rutinas_externo=resultado['archivo_rutinas_externo'],
            resumen=resultado['resumen'],
            costos=resultado['costos'],
            tabla_datos=resultado['tabla_datos'],
            etiquetas=resultado['etiquetas'],
            advertencias=resultado['advertencias'],
            codigo_objeto=lineas_json,
        )

        (salida / 'codigo_objeto.asm').write_text(asm_texto, encoding='utf-8')
        (salida / 'codigo_objeto.txt').write_text(numerado, encoding='utf-8')
        (salida / 'rutinas_usadas.txt').write_text(resultado['rutinas_usadas_txt'], encoding='utf-8')
        (salida / 'costos_codigo_objeto.txt').write_text(resultado['costos_txt'], encoding='utf-8')
        (salida / 'codigo_objeto.json').write_text(
            json.dumps(reporte, ensure_ascii=False, indent=2),
            encoding='utf-8',
        )

        print('=== CÓDIGO OBJETO 8086 V2 (LIMPIO, SIN RUTINAS EMBEBIDAS) ===')
        print(asm_texto, end='')
        r = resultado['resumen']
        print(
            f"Triplos: {r['triplos_entrada']} | Instrucciones MAIN: {r['instrucciones_main']} | "
            f"Costo Dragón: {r['costo_total_dragon']} | Ciclos 8086 est.: {r['costo_total_ciclos_8086']} | "
            f"Código: {r['costo_codigo_bytes']} B | Memoria total: {r['costo_memoria_total_bytes']} B"
        )
        print(f"Reporte detallado de costos en: {salida / 'costos_codigo_objeto.txt'}")
        for adv in resultado['advertencias']:
            print(f'Advertencia: {adv}')
        return 0
    except (OSError, UnicodeError, ValueError, TypeError, KeyError, IndexError) as error:
        invalidar_v2(salida, str(error))
        print(f'Error: {error}')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
