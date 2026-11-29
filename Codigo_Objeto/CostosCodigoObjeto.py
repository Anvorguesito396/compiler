"""Cálculo de costos y subcostos estáticos para código objeto ensamblador 8086.

Implementa dos modelos complementarios:
1. Modelo clásico de compiladores (Aho, Sethi, Ullman - Libro del Dragón, Cap. 8):
   - Costo base por instrucción = 1
   - Operando en registro       = +0
   - Operando en memoria / inmediato / etiqueta = +1
2. Modelo arquitectónico Intel 8086 (estático):
   - Tamaño estimado de cada instrucción en bytes de máquina
   - Ciclos de reloj base + EA (T-states del manual Intel 8086; promedio en saltos y MUL/DIV)
   - Consumo de memoria estática en .DATA y .STACK en bytes
"""
import re

REG16 = {'AX', 'BX', 'CX', 'DX', 'SI', 'DI', 'SP', 'BP', 'DS', 'ES', 'CS', 'SS'}
REG8 = {'AL', 'AH', 'BL', 'BH', 'CL', 'CH', 'DL', 'DH'}
REG_SEG = {'DS', 'ES', 'CS', 'SS'}
REGS = REG16 | REG8

SALTOS_COND = {'JE', 'JZ', 'JNE', 'JNZ', 'JG', 'JGE', 'JL', 'JLE', 'JA', 'JB'}

ORDEN_CATEGORIAS = [
    'sistema',
    'transferencia',
    'aritmetica_logica',
    'comparacion_control',
    'llamadas_es',
    'pila_subrutina',
]

NOMBRES_CATEGORIAS = {
    'sistema': 'Inicialización y salida DOS (segmentos/INT)',
    'transferencia': 'Transferencia y direccionamiento (MOV, LEA)',
    'aritmetica_logica': 'Aritmética y lógica (ADD, SUB, IMUL, IDIV...)',
    'comparacion_control': 'Comparaciones y saltos (CMP, Jcc, JMP, LOOP)',
    'llamadas_es': 'Llamadas a rutinas y E/S (CALL, INT)',
    'pila_subrutina': 'Gestión de pila y retorno (PUSH, POP, RET)',
}


def clasificar_operando(opnd):
    """Clasifica un operando ASM en: reg16, reg8, seg, imm, mem_dir, mem_idx."""
    limpio = re.sub(r'^(BYTE|WORD)\s+PTR\s+', '', opnd.strip(), flags=re.IGNORECASE).strip()
    u = limpio.upper()
    if u in REG_SEG:
        return 'seg', u
    if u in REG16:
        return 'reg16', u
    if u in REG8:
        return 'reg8', u
    if u == '@DATA' or (len(limpio) == 3 and limpio[0] == "'" and limpio[2] == "'"):
        return 'imm', limpio
    if re.fullmatch(r'[0-9][0-9A-Fa-f]*[Hh]', limpio) or re.fullmatch(r'-?[0-9]+', limpio):
        return 'imm', limpio
    if limpio.startswith('[') and limpio.endswith(']'):
        interior = limpio[1:-1].strip()
        tiene_disp = '+' in interior or '-' in interior
        return ('mem_idx_disp' if tiene_disp else 'mem_idx'), limpio
    return 'mem_dir', limpio


def _dividir_argumentos(s):
    if not s.strip():
        return []
    args, buf, comilla = [], [], False
    for ch in s:
        if ch == "'":
            comilla = not comilla
            buf.append(ch)
        elif ch == ',' and not comilla:
            args.append(''.join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    if buf:
        args.append(''.join(buf).strip())
    return args


def evaluar_instruccion_8086(linea_codigo, en_prologo_epilogo=False):
    """Calcula (categoria, costo_dragon, bytes_8086, ciclos_8086) de una instrucción 8086."""
    partes = linea_codigo.strip().split(None, 1)
    op = partes[0].upper()
    args = _dividir_argumentos(partes[1]) if len(partes) > 1 else []
    tipos = [clasificar_operando(a) for a in args]

    # 1. Costo Libro del Dragón: 1 base + 0 por registro + 1 por memoria/inmediato/etiqueta
    costo_opnd = sum(0 if t in {'reg16', 'reg8', 'seg'} else 1 for t, _ in tipos)
    costo_dragon = 1 + costo_opnd

    # 2. Categoría funcional
    if en_prologo_epilogo:
        categoria = 'sistema'
    elif op in {'MOV', 'LEA'}:
        categoria = 'transferencia'
    elif op in {'ADD', 'SUB', 'IMUL', 'MUL', 'IDIV', 'DIV', 'CWD', 'NEG', 'XOR', 'INC', 'DEC'}:
        categoria = 'aritmetica_logica'
    elif op in {'CMP', 'JMP', 'LOOP'} | SALTOS_COND:
        categoria = 'comparacion_control'
    elif op in {'CALL', 'INT'}:
        categoria = 'llamadas_es'
    else:
        categoria = 'pila_subrutina'

    # 3. Tamaño en bytes y ciclos de reloj Intel 8086
    def ea_ciclos(tipo_mem):
        # [SI]/[DI]/[BX] = 5 ciclos; [SI+disp] = 9 ciclos; [disp16] directo = 6 ciclos
        if tipo_mem == 'mem_idx':
            return 5
        if tipo_mem == 'mem_idx_disp':
            return 9
        return 6

    if op == 'MOV':
        (t1, v1), (t2, v2) = tipos
        if t1 == 'seg' or t2 == 'seg':
            tam, ciclos = (2, 2) if (t1 in {'reg16', 'seg'} and t2 in {'reg16', 'seg'}) else (4, 8 + 6)
        elif t1 in {'reg16', 'reg8'} and t2 in {'reg16', 'reg8'}:
            tam, ciclos = 2, 2
        elif t1 in {'reg16', 'reg8'} and t2 == 'imm':
            tam = 2 if t1 == 'reg8' else 3
            ciclos = 4
        elif t1 in {'reg16', 'reg8'} and t2.startswith('mem'):
            if v1 in {'AX', 'AL'} and t2 == 'mem_dir':
                tam, ciclos = 3, 10
            else:
                tam = 2 if t2 == 'mem_idx' else (3 if t2 == 'mem_idx_disp' else 4)
                ciclos = 8 + ea_ciclos(t2)
        elif t1.startswith('mem') and t2 in {'reg16', 'reg8'}:
            if v2 in {'AX', 'AL'} and t1 == 'mem_dir':
                tam, ciclos = 3, 10
            else:
                tam = 2 if t1 == 'mem_idx' else (3 if t1 == 'mem_idx_disp' else 4)
                ciclos = 9 + ea_ciclos(t1)
        else:  # MOV mem, imm
            es_byte = 'BYTE PTR' in args[0].upper()
            tam_imm = 1 if es_byte else 2
            base_b = 2 if t1 == 'mem_idx' else (3 if t1 == 'mem_idx_disp' else 4)
            tam = base_b + tam_imm
            ciclos = 10 + ea_ciclos(t1)
    elif op == 'LEA':
        t2 = tipos[1][0]
        tam = 2 if t2 == 'mem_idx' else (3 if t2 == 'mem_idx_disp' else 4)
        ciclos = 2 + ea_ciclos(t2)
    elif op in {'ADD', 'SUB', 'XOR', 'CMP'}:
        (t1, v1), (t2, v2) = tipos
        es_cmp = (op == 'CMP')
        if t1 in {'reg16', 'reg8'} and t2 in {'reg16', 'reg8'}:
            tam, ciclos = 2, 3
        elif t1 in {'reg16', 'reg8'} and t2 == 'imm':
            if v1 == 'AL':
                tam = 2
            elif t1 == 'reg8' or v1 == 'AX':
                tam = 3
            else:
                tam = 3
            ciclos = 4
        elif t1 in {'reg16', 'reg8'} and t2.startswith('mem'):
            tam = 2 if t2 == 'mem_idx' else (3 if t2 == 'mem_idx_disp' else 4)
            ciclos = 9 + ea_ciclos(t2)
        elif t1.startswith('mem') and t2 == 'imm':
            tam = (2 if t1 == 'mem_idx' else (3 if t1 == 'mem_idx_disp' else 4)) + 1
            ciclos = (10 if es_cmp else 17) + ea_ciclos(t1)
        else:
            tam, ciclos = 4, (9 if es_cmp else 16) + ea_ciclos(t1)
    elif op == 'IMUL':
        tam, ciclos = 2, 141  # Rango 8086 r16: 128..154 ciclos (promedio 141)
    elif op == 'MUL':
        tam, ciclos = 2, 126  # Rango 8086 r16: 118..133 ciclos (promedio 126)
    elif op == 'IDIV':
        tam, ciclos = 2, 175  # Rango 8086 r16: 165..184 ciclos (promedio 175)
    elif op == 'DIV':
        tam, ciclos = 2, 153  # Rango 8086 r16: 144..162 ciclos (promedio 153)
    elif op == 'CWD':
        tam, ciclos = 1, 5
    elif op == 'NEG':
        tam, ciclos = 2, 3
    elif op in {'INC', 'DEC'}:
        t1 = tipos[0][0]
        tam, ciclos = (1, 2) if t1 == 'reg16' else (2, 3)
    elif op == 'JMP':
        tam, ciclos = 3, 15
    elif op in SALTOS_COND:
        tam, ciclos = 2, 10   # 16 ciclos tomado / 4 no tomado (promedio 10)
    elif op == 'LOOP':
        tam, ciclos = 2, 11   # 17 ciclos tomado / 5 no tomado (promedio 11)
    elif op == 'CALL':
        tam, ciclos = 3, 19
    elif op == 'RET':
        tam, ciclos = 1, 8
    elif op == 'PUSH':
        tam, ciclos = 1, 11
    elif op == 'POP':
        tam, ciclos = 1, 8
    elif op == 'INT':
        tam, ciclos = 2, 51
    else:
        raise ValueError(f'Instrucción no reconocida en análisis de costos: {linea_codigo}')

    return dict(
        instruccion=linea_codigo.strip(),
        mnemonico=op,
        categoria=categoria,
        costo_dragon=costo_dragon,
        bytes_8086=tam,
        ciclos_8086=ciclos,
    )


def _sumar_items(items):
    return dict(
        instrucciones=len(items),
        costo_dragon=sum(x['costo_dragon'] for x in items),
        bytes_8086=sum(x['bytes_8086'] for x in items),
        ciclos_8086=sum(x['ciclos_8086'] for x in items),
    )


def analizar_costos_objeto(asm_texto, tabla_datos, rutinas_requeridas=(), procs_externos=None, bytes_stack=256):
    """Analiza costos totales y subcostos de MAIN PROC, .DATA y rutinas externas."""
    m_main = re.search(r'^MAIN\s+PROC\b(.*?)^MAIN\s+ENDP\b', asm_texto, flags=re.MULTILINE | re.DOTALL)
    if not m_main:
        raise ValueError('No se encontró el bloque MAIN PROC .. MAIN ENDP en el código objeto.')

    lineas_main = m_main.group(1).splitlines()

    # Agrupar instrucciones por sección: Prólogo, cada Triplo [i] y Epílogo.
    bloque_actual = ('prologo', 'Prólogo (inicialización DS/ES)')
    bloques_orden = [bloque_actual]
    mapa_bloques = {bloque_actual: []}
    todas_main = []

    for cruda in lineas_main:
        s = cruda.strip()
        if not s:
            continue
        m_triplo = re.match(r'^;\s*\[([0-9]+)\]\s*(.+)$', s)
        if m_triplo:
            idx_t = int(m_triplo.group(1))
            desc_t = m_triplo.group(2).strip()
            bloque_actual = (f'triplo_{idx_t}', f'[{idx_t}] {desc_t}')
            if bloque_actual not in mapa_bloques:
                bloques_orden.append(bloque_actual)
                mapa_bloques[bloque_actual] = []
            continue
        if s.startswith('; Fin del programa'):
            bloque_actual = ('epilogo', 'Epílogo (salida DOS INT 21h)')
            if bloque_actual not in mapa_bloques:
                bloques_orden.append(bloque_actual)
                mapa_bloques[bloque_actual] = []
            continue
        if s.startswith(';') or s.endswith(':'):
            continue

        es_sis = bloque_actual[0] in {'prologo', 'epilogo'}
        info = evaluar_instruccion_8086(s, en_prologo_epilogo=es_sis)
        mapa_bloques[bloque_actual].append(info)
        todas_main.append(info)

    total_main = _sumar_items(todas_main)

    # Subcostos por categoría de instrucción en MAIN
    por_categoria = []
    for clave in ORDEN_CATEGORIAS:
        grupo = [x for x in todas_main if x['categoria'] == clave]
        if not grupo:
            continue
        res = _sumar_items(grupo)
        pct_dragon = (res['costo_dragon'] * 100.0 / total_main['costo_dragon']) if total_main['costo_dragon'] else 0.0
        pct_ciclos = (res['ciclos_8086'] * 100.0 / total_main['ciclos_8086']) if total_main['ciclos_8086'] else 0.0
        por_categoria.append(dict(
            clave=clave,
            nombre=NOMBRES_CATEGORIAS[clave],
            porcentaje_dragon=round(pct_dragon, 2),
            porcentaje_ciclos=round(pct_ciclos, 2),
            **res,
        ))

    # Subcostos por triplo / bloque en MAIN
    por_bloque = []
    for par_bloque in bloques_orden:
        clave_b, titulo_b = par_bloque
        items_b = mapa_bloques[par_bloque]
        if not items_b:
            continue
        por_bloque.append(dict(
            clave=clave_b,
            bloque=titulo_b,
            **_sumar_items(items_b),
            detalle_instrucciones=items_b,
        ))

    # Subcostos de memoria estática (.DATA + .STACK)
    bytes_vars = sum(d['bytes'] for d in tabla_datos if d['categoria'] == 'variable')
    bytes_tmps = sum(d['bytes'] for d in tabla_datos if d['categoria'] == 'temporal')
    bytes_strs = sum(d['bytes'] for d in tabla_datos if d['categoria'] == 'literal_cadena')
    bytes_data_prog = bytes_vars + bytes_tmps + bytes_strs
    memoria = dict(
        variables_bytes=bytes_vars,
        variables_cantidad=sum(1 for d in tabla_datos if d['categoria'] == 'variable'),
        temporales_bytes=bytes_tmps,
        temporales_cantidad=sum(1 for d in tabla_datos if d['categoria'] == 'temporal'),
        literales_cadena_bytes=bytes_strs,
        literales_cadena_cantidad=sum(1 for d in tabla_datos if d['categoria'] == 'literal_cadena'),
        total_data_programa_bytes=bytes_data_prog,
        stack_bytes=bytes_stack,
        total_imagen_programa_bytes=total_main['bytes_8086'] + bytes_data_prog + bytes_stack,
    )

    # Subcostos opcionales de las rutinas externas (rutinas_usadas.txt)
    rutinas_detalle = []
    items_rutinas_todas = []
    if procs_externos and rutinas_requeridas:
        for nombre_r in rutinas_requeridas:
            cuerpo_r = procs_externos.get(nombre_r, '')
            items_r = []
            for cruda in cuerpo_r.splitlines():
                s = cruda.strip()
                if not s or s.startswith(';') or s.endswith(':'):
                    continue
                if re.match(r'^[A-Za-z_][A-Za-z0-9_]*\s+(PROC|ENDP)\b', s, flags=re.IGNORECASE):
                    continue
                es_sis_r = (s.upper().startswith('INT '))
                info_r = evaluar_instruccion_8086(s, en_prologo_epilogo=es_sis_r)
                items_r.append(info_r)
                items_rutinas_todas.append(info_r)
            rutinas_detalle.append(dict(rutina=nombre_r, **_sumar_items(items_r)))

    total_rutinas = _sumar_items(items_rutinas_todas)
    total_con_rutinas = dict(
        instrucciones=total_main['instrucciones'] + total_rutinas['instrucciones'],
        costo_dragon=total_main['costo_dragon'] + total_rutinas['costo_dragon'],
        bytes_8086=total_main['bytes_8086'] + total_rutinas['bytes_8086'],
        ciclos_8086=total_main['ciclos_8086'] + total_rutinas['ciclos_8086'],
    )

    return dict(
        criterios=dict(
            dragon='Costo por instrucción = 1 (base) + 0 por registro + 1 por operando en memoria/inmediato/etiqueta.',
            intel_8086='Bytes y ciclos estáticos del manual Intel 8086 (EA directo=6; promedios en Jcc=10, LOOP=11, IMUL=141, IDIV=175).',
        ),
        total_codigo_objeto=total_main,
        subcostos_por_categoria=por_categoria,
        subcostos_memoria=memoria,
        subcostos_por_triplo=por_bloque,
        rutinas_externas=dict(
            detalle=rutinas_detalle,
            subtotal_rutinas=total_rutinas,
            total_programa_mas_rutinas=total_con_rutinas,
        ),
    )


def formatear_reporte_costos_txt(costos):
    """Genera un informe tabular claro en texto plano con costo total y subcostos."""
    tm = costos['total_codigo_objeto']
    mem = costos['subcostos_memoria']
    rut = costos['rutinas_externas']

    lineas = [
        '=================================================================================',
        '              REPORTE DE COSTOS Y SUBCOSTOS DEL CÓDIGO OBJETO (8086)             ',
        '=================================================================================',
        '',
        'MODELOS DE EVALUACIÓN APLICADOS (ANÁLISIS ESTÁTICO):',
        '  1) Costo Teórico (Libro del Dragón - Aho, Sethi, Ullman):',
        '     - Base por instrucción = 1 unidad',
        '     - Operando en registro = +0 unidades',
        '     - Operando en memoria, inmediato o etiqueta = +1 unidad',
        '  2) Costo Arquitectónico Intel 8086:',
        '     - Tamaño de código máquina estimado (bytes) y ciclos base + EA (T-states)',
        '     - Promedios estáticos en saltos condicionales (10), IMUL (141) e IDIV (175)',
        '',
        '---------------------------------------------------------------------------------',
        ' 1. COSTO TOTAL GENERAL DEL CÓDIGO OBJETO (MAIN PROC + MEMORIA DEL PROGRAMA)',
        '---------------------------------------------------------------------------------',
        f"  Total de instrucciones 8086 (MAIN)  : {tm['instrucciones']} instrucciones",
        f"  COSTO TOTAL (Libro del Dragón)      : {tm['costo_dragon']} unidades",
        f"  COSTO TOTAL DE TIEMPO (8086 est.)   : {tm['ciclos_8086']} ciclos (T-states)",
        f"  Tamaño del código máquina (.CODE)   : {tm['bytes_8086']} bytes",
        f"  Tamaño de datos del programa (.DATA): {mem['total_data_programa_bytes']} bytes",
        f"  Tamaño de pila reservada (.STACK)   : {mem['stack_bytes']} bytes",
        f"  COSTO TOTAL DE MEMORIA              : {mem['total_imagen_programa_bytes']} bytes",
        '',
        '---------------------------------------------------------------------------------',
        ' 2. SUBCOSTOS POR CATEGORÍA DE INSTRUCCIÓN (DESGLOSE DE MAIN PROC)',
        '---------------------------------------------------------------------------------',
        f"{'Categoría':<46} {'Instr':>5} {'Dragón':>8} {'%Drag':>7} {'Bytes':>6} {'Ciclos':>8}",
        '-' * 81,
    ]

    for cat in costos['subcostos_por_categoria']:
        nombre_corto = cat['nombre'][:45]
        lineas.append(
            f"{nombre_corto:<46} {cat['instrucciones']:>5} {cat['costo_dragon']:>8} "
            f"{cat['porcentaje_dragon']:>6.1f}% {cat['bytes_8086']:>6} {cat['ciclos_8086']:>8}"
        )

    lineas.extend([
        '-' * 81,
        f"{'SUMA TOTAL (MAIN PROC)':<46} {tm['instrucciones']:>5} {tm['costo_dragon']:>8} "
        f"{100.0 if tm['costo_dragon'] else 0.0:>6.1f}% {tm['bytes_8086']:>6} {tm['ciclos_8086']:>8}",
        '',
        '---------------------------------------------------------------------------------',
        ' 3. SUBCOSTOS DE MEMORIA ESTÁTICA (.DATA Y .STACK)',
        '---------------------------------------------------------------------------------',
        f"{'Segmento / Categoría':<46} {'Elementos':>12} {'Tamaño (bytes)':>18}",
        '-' * 81,
        f"{'Variables del programa (.DATA)':<46} {mem['variables_cantidad']:>12} {mem['variables_bytes']:>18}",
        f"{'Temporales de triplos (.DATA)':<46} {mem['temporales_cantidad']:>12} {mem['temporales_bytes']:>18}",
        f"{'Literales de cadena ASCIIZ (.DATA)':<46} {mem['literales_cadena_cantidad']:>12} {mem['literales_cadena_bytes']:>18}",
        '-' * 81,
        f"{'Subtotal segmento .DATA del programa':<46} {'':>12} {mem['total_data_programa_bytes']:>18}",
        f"{'Segmento .CODE (MAIN PROC)':<46} {tm['instrucciones']:>12} {tm['bytes_8086']:>18}",
        f"{'Segmento .STACK (100h)':<46} {1:>12} {mem['stack_bytes']:>18}",
        '-' * 81,
        f"{'COSTO TOTAL DE MEMORIA DEL PROGRAMA':<46} {'':>12} {mem['total_imagen_programa_bytes']:>18}",
        '',
        '---------------------------------------------------------------------------------',
        ' 4. SUBCOSTOS POR TRIPLO OPTIMIZADO TRADUCIDO',
        '---------------------------------------------------------------------------------',
        f"{'Bloque / Triplo':<46} {'Instr':>5} {'Dragón':>8} {'Bytes':>7} {'Ciclos':>10}",
        '-' * 81,
    ])

    for b in costos['subcostos_por_triplo']:
        titulo = b['bloque'][:45]
        lineas.append(
            f"{titulo:<46} {b['instrucciones']:>5} {b['costo_dragon']:>8} "
            f"{b['bytes_8086']:>7} {b['ciclos_8086']:>10}"
        )

    lineas.extend([
        '-' * 81,
        f"{'TOTAL ACUMULADO POR BLOQUES':<46} {tm['instrucciones']:>5} {tm['costo_dragon']:>8} "
        f"{tm['bytes_8086']:>7} {tm['ciclos_8086']:>10}",
        '',
        '---------------------------------------------------------------------------------',
        ' 5. COSTO ADICIONAL OPCIONAL: RUTINAS EXTERNAS REQUERIDAS (rutinas_usadas.txt)',
        '---------------------------------------------------------------------------------',
    ])

    if rut['detalle']:
        lineas.extend([
            f"{'Procedimiento externo':<46} {'Instr':>5} {'Dragón':>8} {'Bytes':>7} {'Ciclos':>10}",
            '-' * 81,
        ])
        for r in rut['detalle']:
            lineas.append(
                f"{r['rutina']:<46} {r['instrucciones']:>5} {r['costo_dragon']:>8} "
                f"{r['bytes_8086']:>7} {r['ciclos_8086']:>10}"
            )
        sub_r = rut['subtotal_rutinas']
        tot_all = rut['total_programa_mas_rutinas']
        lineas.extend([
            '-' * 81,
            f"{'Subtotal rutinas externas (.CODE)':<46} {sub_r['instrucciones']:>5} {sub_r['costo_dragon']:>8} "
            f"{sub_r['bytes_8086']:>7} {sub_r['ciclos_8086']:>10}",
            f"{'TOTAL GLOBAL SI SE ENLAZAN RUTINAS (MAIN+RT)':<46} {tot_all['instrucciones']:>5} {tot_all['costo_dragon']:>8} "
            f"{tot_all['bytes_8086']:>7} {tot_all['ciclos_8086']:>10}",
        ])
    else:
        lineas.append('  (El programa no requiere rutinas externas).')

    lineas.append('=================================================================================')
    return '\n'.join(lineas) + '\n'
