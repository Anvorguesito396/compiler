"""Generador de código objeto en ensamblador 8086 (MASM/TASM/EMU8086).

Traduce los triplos optimizados en formato JSON (optimizador/output/triplos_optimizados.json)
a un archivo ensamblador 8086 completo (.MODEL SMALL, .STACK, .DATA, .CODE) con rutinas
de entrada/salida DOS (INT 21h) y reportes auxiliares en JSON y texto numerado.
"""
import argparse
import json
from pathlib import Path
import re
import sys

RAIZ = Path(__file__).resolve().parents[1]

ARITMETICOS = {'MAS', 'MENOS', 'MUL', 'DIV'}
RELACIONALES = {'MAYOR', 'MENOR'}
BINARIOS = ARITMETICOS | RELACIONALES | {'IGUAL'}
CALCULOS = BINARIOS | {'NEG', 'COPIA'}
OPERACIONES_VALIDAS = CALCULOS | {'=', 'LEER', 'IMPRIMIR', 'JMP', 'JMPF'}
TIPOS_VALIDOS = {'ent', 'cad', 'bool'}

INT16_MIN = -32768
INT16_MAX = 32767
TAM_CADENA = 128  # 127 caracteres utiles + terminador nulo (0)


def es_referencia(s):
    return isinstance(s, str) and bool(re.fullmatch(r'\[[0-9]+\]', s))


def es_entero(s):
    return isinstance(s, str) and bool(re.fullmatch(r'-?[0-9]+', s))


def es_booleano(s):
    return isinstance(s, str) and s in ('verdadero', 'falso')


def es_cadena(s):
    return isinstance(s, str) and bool(re.fullmatch(r'"[^"\r\n]*"', s))


def es_identificador(s):
    return isinstance(s, str) and bool(re.fullmatch(r'[A-Za-z][A-Za-z0-9]*', s))


def es_literal(s):
    return es_entero(s) or es_booleano(s) or es_cadena(s)


def cargar_simbolos(ruta):
    """Carga tabla_simbolos desde analisis.json o un JSON simple {nombre: tipo}."""
    datos = json.loads(Path(ruta).read_text(encoding='utf-8-sig'))
    if not isinstance(datos, dict):
        raise ValueError('El archivo de símbolos debe ser un objeto JSON.')
    if 'tabla_simbolos' in datos:
        if datos.get('exito') is False:
            raise ValueError('El archivo de análisis semántico no tiene exito=true.')
        tabla = datos['tabla_simbolos']
    else:
        tabla = datos
    if not isinstance(tabla, dict):
        raise ValueError('tabla_simbolos inválida.')
    resultado = {}
    for nombre, tipo in tabla.items():
        if isinstance(tipo, dict):
            tipo = tipo.get('tipo') or tipo.get('tipo_dato')
        if not es_identificador(nombre) or tipo not in TIPOS_VALIDOS:
            raise ValueError(f'Entrada de símbolo inválida: {nombre!r}: {tipo!r}')
        resultado[nombre] = tipo
    return resultado


def validar_triplos(datos):
    """Valida el JSON de triplos optimizados y devuelve la lista normalizada."""
    if not isinstance(datos, dict) or datos.get('exito') is not True:
        raise ValueError('Se requiere un JSON de triplos optimizados con exito=true.')
    ts = datos.get('triplos')
    if not isinstance(ts, list):
        raise ValueError('El campo "triplos" debe ser una lista.')
    indirectos = datos.get('indirectos')
    if indirectos != list(range(len(ts))):
        raise ValueError('Tabla indirecta inválida; se esperan índices contiguos 0..N-1.')

    n = len(ts)
    normalizados = []

    def validar_operando(val, indice, permitir_vacio=False):
        if permitir_vacio and val == '':
            return ''
        if not isinstance(val, str):
            raise ValueError(f'Operando no textual en triplo {indice}: {val!r}')
        if es_referencia(val):
            ref = int(val[1:-1])
            if not (0 <= ref < indice) or ts[ref].get('op') not in CALCULOS:
                raise ValueError(f'Referencia temporal inválida {val} en triplo {indice}.')
            return val
        if es_entero(val):
            num = int(val)
            if not (INT16_MIN <= num <= INT16_MAX):
                raise ValueError(
                    f'Literal entero {num} fuera del rango 8086 de 16 bits con signo '
                    f'({INT16_MIN}..{INT16_MAX}) en triplo {indice}.'
                )
            return val
        if es_booleano(val) or es_cadena(val) or es_identificador(val):
            return val
        raise ValueError(f'Operando inválido {val!r} en triplo {indice}.')

    for i, t in enumerate(ts):
        if not isinstance(t, dict):
            raise ValueError(f'Triplo inválido en posición {i}.')
        if t.get('indice') != i:
            raise ValueError(f'Índice de triplo inconsistente en {i}: se encontró {t.get("indice")!r}.')
        op = t.get('op')
        a = t.get('arg1')
        b = t.get('arg2')
        if op not in OPERACIONES_VALIDAS:
            raise ValueError(f'Operación desconocida {op!r} en triplo {i}.')

        if op in BINARIOS:
            a = validar_operando(a, i)
            b = validar_operando(b, i)
        elif op in {'NEG', 'COPIA', 'IMPRIMIR'}:
            a = validar_operando(a, i)
            b = ''
        elif op == '=':
            a = validar_operando(a, i)
            if not es_identificador(b):
                raise ValueError(f'Destino de asignación inválido {b!r} en triplo {i}.')
        elif op == 'LEER':
            if not es_identificador(a):
                raise ValueError(f'Variable de lectura inválida {a!r} en triplo {i}.')
            b = ''
        elif op in {'JMP', 'JMPF'}:
            if op == 'JMPF':
                a = validar_operando(a, i)
            else:
                a = ''
            if type(b) is not int or not (0 <= b <= n):
                raise ValueError(f'Destino de salto inválido {b!r} en triplo {i} (rango válido 0..{n}).')
        normalizados.append(dict(indice=i, op=op, arg1=a, arg2=b))

    return normalizados


def inferir_tipos(triplos, tabla_simbolos=None):
    """Infiere y valida los tipos (ent, cad, bool) de variables y temporales."""
    tipos = {}
    advertencias = []

    if tabla_simbolos:
        for nombre, tipo in tabla_simbolos.items():
            if tipo in TIPOS_VALIDOS:
                tipos[nombre] = tipo

    def tipo_de(opnd):
        if es_entero(opnd):
            return 'ent'
        if es_booleano(opnd):
            return 'bool'
        if es_cadena(opnd):
            return 'cad'
        return tipos.get(opnd)

    def fijar(clave, tipo, contexto):
        if es_literal(clave):
            actual = tipo_de(clave)
            if actual != tipo:
                raise ValueError(f'Conflicto de tipos en {contexto}: {clave} es {actual}, se esperaba {tipo}.')
            return False
        actual = tipos.get(clave)
        if actual is None:
            tipos[clave] = tipo
            return True
        if actual != tipo:
            raise ValueError(f'Conflicto de tipos en {contexto}: {clave} es {actual}, se esperaba {tipo}.')
        return False

    def unificar(x, y, contexto):
        tx, ty = tipo_de(x), tipo_de(y)
        cambio = False
        if tx is not None and ty is not None:
            if tx != ty:
                raise ValueError(f'Conflicto de tipos en {contexto}: {x} ({tx}) y {y} ({ty}).')
        elif tx is not None:
            cambio |= fijar(y, tx, contexto)
        elif ty is not None:
            cambio |= fijar(x, ty, contexto)
        return cambio

    variables_usadas = []
    temporales_usados = []

    def registrar_simbolo(s):
        if es_identificador(s) and s not in variables_usadas:
            variables_usadas.append(s)

    for t in triplos:
        i, op, a, b = t['indice'], t['op'], t['arg1'], t['arg2']
        if op in CALCULOS:
            temporales_usados.append(f'[{i}]')
        if op in BINARIOS:
            registrar_simbolo(a)
            registrar_simbolo(b)
        elif op in {'NEG', 'COPIA', 'IMPRIMIR', 'JMPF'}:
            registrar_simbolo(a)
        elif op == '=':
            registrar_simbolo(a)
            registrar_simbolo(b)
        elif op == 'LEER':
            registrar_simbolo(a)

    # Iteración hasta punto fijo para propagar tipos a través de copias y asignaciones.
    cambio = True
    while cambio:
        cambio = False
        for t in triplos:
            i, op, a, b = t['indice'], t['op'], t['arg1'], t['arg2']
            ctx = f'triplo {i} ({op})'
            ref_i = f'[{i}]'
            if op in ARITMETICOS:
                cambio |= fijar(a, 'ent', ctx)
                cambio |= fijar(b, 'ent', ctx)
                cambio |= fijar(ref_i, 'ent', ctx)
            elif op == 'NEG':
                cambio |= fijar(a, 'ent', ctx)
                cambio |= fijar(ref_i, 'ent', ctx)
            elif op in RELACIONALES:
                cambio |= fijar(a, 'ent', ctx)
                cambio |= fijar(b, 'ent', ctx)
                cambio |= fijar(ref_i, 'bool', ctx)
            elif op == 'IGUAL':
                cambio |= unificar(a, b, ctx)
                cambio |= fijar(ref_i, 'bool', ctx)
            elif op == 'JMPF':
                cambio |= fijar(a, 'bool', ctx)
            elif op == '=':
                cambio |= unificar(a, b, ctx)
            elif op == 'COPIA':
                cambio |= unificar(a, ref_i, ctx)

    # Variables sin restricciones de tipo (p. ej. solo LEER/IMPRIMIR sin tabla de símbolos).
    for var in variables_usadas:
        if var not in tipos:
            tipos[var] = 'ent'
            advertencias.append(
                f"No se pudo inferir el tipo de la variable '{var}' solo desde los triplos; "
                "se asumió 'ent'. Pasa --simbolos para usar tipos exactos."
            )
    for tmp in temporales_usados:
        if tmp not in tipos:
            tipos[tmp] = 'ent'
            advertencias.append(f"No se pudo inferir el tipo del temporal '{tmp}'; se asumió 'ent'.")

    # Última verificación de consistencia tras completar defaults.
    for t in triplos:
        i, op, a, b = t['indice'], t['op'], t['arg1'], t['arg2']
        ctx = f'triplo {i} ({op})'
        if op == 'IGUAL':
            unificar(a, b, ctx)
        elif op == '=':
            unificar(a, b, ctx)
        elif op == 'COPIA':
            unificar(a, f'[{i}]', ctx)

    return tipos, variables_usadas, temporales_usados, advertencias


def formatear_db_cadena(texto):
    """Convierte una cadena Python a directivas DB válidas en MASM/TASM/EMU8086."""
    if not texto:
        return ['0']
    raw_bytes = texto.encode('cp850', errors='replace')
    elementos = []
    buffer_ascii = []

    def volcar_ascii():
        if buffer_ascii:
            elementos.append("'" + ''.join(buffer_ascii) + "'")
            buffer_ascii.clear()

    for b in raw_bytes:
        # ASCII imprimible seguro excluyendo comilla simple (39)
        if 32 <= b <= 126 and b != 39:
            buffer_ascii.append(chr(b))
        else:
            volcar_ascii()
            elementos.append(str(b))
    volcar_ascii()
    elementos.append('0')

    # Agrupar elementos en líneas cortas (<= 60 caracteres) para compatibilidad MASM/EMU8086.
    lineas = []
    actual = []
    largo = 0
    for elem in elementos:
        extra = len(elem) + (2 if actual else 0)
        if actual and largo + extra > 60:
            lineas.append(', '.join(actual))
            actual = [elem]
            largo = len(elem)
        else:
            actual.append(elem)
            largo += extra
    if actual:
        lineas.append(', '.join(actual))
    return lineas


def formatear_inmediato_entero(valor):
    """Formatea un entero de 16 bits con signo de forma segura para MASM/TASM/EMU8086."""
    if valor == INT16_MIN:
        return '8000h'
    return str(valor)


def describir_triplo(t):
    """Genera un comentario legible de tres direcciones para el triplo."""
    simbolos = dict(MAS='+', MENOS='-', MUL='*', DIV='/', MAYOR='>', MENOR='<', IGUAL='==')
    i, op, a, b = t['indice'], t['op'], t['arg1'], t['arg2']
    if op in simbolos:
        return f'[{i}] = {a} {simbolos[op]} {b}'
    if op == 'NEG':
        return f'[{i}] = -{a}'
    if op == 'COPIA':
        return f'[{i}] = {a}'
    if op == '=':
        return f'{b} = {a}'
    if op == 'LEER':
        return f'leer {a}'
    if op == 'IMPRIMIR':
        return f'imprimir {a}'
    if op == 'JMP':
        return f'goto L{b}'
    return f'ifFalse {a} goto L{b}'


class GeneradorCodigoObjeto8086:
    """Genera ensamblador 8086 (.MODEL SMALL) a partir de triplos optimizados."""

    def __init__(self):
        self.variables_asm = {}      # nombre fuente -> etiqueta ASM (var_...)
        self.temporales_asm = {}     # "[i]" -> etiqueta ASM (tmp_i)
        self.cadenas_literal = {}    # contenido sin comillas -> etiqueta ASM (str_k)
        self.orden_cadenas = []      # lista de (etiqueta, contenido)
        self.rutinas = set()         # conjunto de rutinas runtime requeridas
        self.tipos = {}
        self.advertencias = []

    def _asignar_nombres_variables(self, variables):
        # En 8086 MASM/TASM/EMU8086 los identificadores no distinguen mayúsculas.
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
        """Devuelve un operando ASM (inmediato o variable WORD) para tipos ent/bool."""
        if es_entero(opnd):
            return formatear_inmediato_entero(int(opnd))
        if es_booleano(opnd):
            return '1' if opnd == 'verdadero' else '0'
        if es_referencia(opnd):
            return self.temporales_asm[opnd]
        return self.variables_asm[opnd]

    def _direccion_cadena_asm(self, opnd):
        """Devuelve la etiqueta de memoria en .DATA para una cadena."""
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

        # ── Generación del cuerpo principal (MAIN) ─────────────────────────────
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
                # Verificar división entre cero en tiempo de ejecución (salvo constante != 0).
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
                tipo_op = self._tipo(a)
                if tipo_op == 'cad':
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
                tipo_op = self._tipo(a)
                dest = self.temporales_asm[f'[{i}]']
                if tipo_op == 'cad':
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
                tipo_dest = self._tipo(b)
                dest = self.variables_asm[b]
                if tipo_dest == 'cad':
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
            elif op == 'JMP':
                cuerpo.append(f'    JMP L{b}')
            elif op == 'JMPF':
                # Patrón seguro en 8086: evita desbordar el alcance de ±127 bytes de JZ/JE.
                cuerpo.extend([
                    f'    MOV AX, {self._valor_escalar_asm(a)}',
                    '    CMP AX, 0',
                    f'    JNE _NO_JMPF_{i}',
                    f'    JMP L{b}',
                    f'_NO_JMPF_{i}:',
                ])

        cuerpo.append(f'{etiqueta_fin}:')
        cuerpo.append('    ; Fin del programa (DOS INT 21h / AH=4Ch)')
        cuerpo.append('    MOV AX, 4C00h')
        cuerpo.append('    INT 21h')

        # ── Sección .DATA ──────────────────────────────────────────────────────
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

        datos_rt = self._construir_datos_runtime()
        if datos_rt:
            seccion_data.append('    ; Datos auxiliares de rutinas runtime')
            seccion_data.extend(datos_rt)

        # ── Ensamble del archivo completo ──────────────────────────────────────
        lineas_asm = [
            '; =========================================================================',
            '; Código objeto generado automáticamente - Arquitectura 8086 (16 bits)',
            '; Compatible con MASM / TASM / EMU8086 (.MODEL SMALL, DOS INT 21h)',
            '; =========================================================================',
            '.MODEL SMALL',
            '.STACK 100h',
            '',
            '.DATA',
        ]
        lineas_asm.extend(seccion_data if seccion_data else ['    ; Sin variables en .DATA'])
        lineas_asm.extend([
            '',
            '.CODE',
            'MAIN PROC',
            '    MOV AX, @DATA',
            '    MOV DS, AX',
            '    MOV ES, AX',
            '',
        ])
        lineas_asm.extend(cuerpo)
        lineas_asm.append('MAIN ENDP')

        rutinas_ordenadas = self._construir_rutinas_runtime()
        if rutinas_ordenadas:
            lineas_asm.extend([
                '',
                '; =========================================================================',
                '; Rutinas auxiliares de tiempo de ejecución (8086 puro + DOS INT 21h)',
                '; =========================================================================',
            ])
            lineas_asm.extend(rutinas_ordenadas)

        lineas_asm.extend(['', 'END MAIN', ''])
        texto_asm = '\n'.join(lineas_asm)

        instrucciones_codigo = [
            linea.strip() for linea in cuerpo
            if linea.strip() and not linea.strip().startswith(';') and not linea.strip().endswith(':')
        ]

        etiquetas = [f'L{i}' for i in sorted(destinos_salto)]
        if etiqueta_fin not in etiquetas:
            etiquetas.append(etiqueta_fin)

        return dict(
            exito=True,
            arquitectura='8086 (MASM/TASM/EMU8086, .MODEL SMALL)',
            resumen=dict(
                triplos_entrada=len(triplos),
                variables=len(variables),
                temporales=len(temporales),
                literales_cadena=len(self.orden_cadenas),
                instrucciones_main=len(instrucciones_codigo),
                total_lineas_asm=len(texto_asm.splitlines()),
                rutinas_runtime=sorted(self.rutinas),
            ),
            tabla_datos=tabla_datos,
            etiquetas=etiquetas,
            advertencias=self.advertencias,
            asm=texto_asm,
        )

    def _construir_datos_runtime(self):
        lineas = []
        if '_RT_PRINT_BOOL' in self.rutinas or '_RT_READ_BOOL' in self.rutinas:
            lineas.append("    _rt_str_true DB 'verdadero', 0")
        if '_RT_PRINT_BOOL' in self.rutinas:
            lineas.append("    _rt_str_false DB 'falso', 0")
        if '_RT_ERR_DIV0' in self.rutinas:
            lineas.append("    _rt_msg_div0 DB 'Error en tiempo de ejecucion: division entre cero', 0")
        if self.rutinas & {'_RT_READ_INT', '_RT_READ_STR', '_RT_READ_BOOL'}:
            lineas.append(f'    _rt_inbuf DB {TAM_CADENA - 1}, 0, {TAM_CADENA} DUP(0)')
        if '_RT_READ_BOOL' in self.rutinas:
            lineas.append(f'    _rt_boolbuf DB {TAM_CADENA} DUP(0)')
        return lineas

    def _construir_rutinas_runtime(self):
        bloques = []

        if '_RT_PRINT_NL' in self.rutinas:
            bloques.append("""
_RT_PRINT_NL PROC
    PUSH AX
    PUSH DX
    MOV AH, 02h
    MOV DL, 0Dh
    INT 21h
    MOV AH, 02h
    MOV DL, 0Ah
    INT 21h
    POP DX
    POP AX
    RET
_RT_PRINT_NL ENDP""".lstrip('\n'))

        if '_RT_PRINT_STR' in self.rutinas:
            bloques.append("""
_RT_PRINT_STR PROC
    PUSH AX
    PUSH DX
    PUSH SI
_RT_PSTR_LOOP:
    MOV DL, [SI]
    CMP DL, 0
    JE _RT_PSTR_END
    MOV AH, 02h
    INT 21h
    INC SI
    JMP _RT_PSTR_LOOP
_RT_PSTR_END:
    POP SI
    POP DX
    POP AX
    RET
_RT_PRINT_STR ENDP""".lstrip('\n'))

        if '_RT_PRINT_INT' in self.rutinas:
            bloques.append("""
_RT_PRINT_INT PROC
    PUSH AX
    PUSH BX
    PUSH CX
    PUSH DX
    CMP AX, 0
    JGE _RT_PINT_POS
    PUSH AX
    MOV AH, 02h
    MOV DL, '-'
    INT 21h
    POP AX
    NEG AX
_RT_PINT_POS:
    MOV BX, 10
    XOR CX, CX
_RT_PINT_DIV:
    XOR DX, DX
    DIV BX
    ADD DL, '0'
    PUSH DX
    INC CX
    CMP AX, 0
    JNE _RT_PINT_DIV
_RT_PINT_OUT:
    POP DX
    MOV AH, 02h
    INT 21h
    LOOP _RT_PINT_OUT
    POP DX
    POP CX
    POP BX
    POP AX
    RET
_RT_PRINT_INT ENDP""".lstrip('\n'))

        if '_RT_PRINT_BOOL' in self.rutinas:
            bloques.append("""
_RT_PRINT_BOOL PROC
    PUSH SI
    CMP AX, 0
    JE _RT_PBOOL_F
    LEA SI, _rt_str_true
    JMP _RT_PBOOL_GO
_RT_PBOOL_F:
    LEA SI, _rt_str_false
_RT_PBOOL_GO:
    CALL _RT_PRINT_STR
    POP SI
    RET
_RT_PRINT_BOOL ENDP""".lstrip('\n'))

        if '_RT_COPY_STR' in self.rutinas:
            bloques.append(f"""
_RT_COPY_STR PROC
    PUSH AX
    PUSH CX
    PUSH SI
    PUSH DI
    MOV CX, {TAM_CADENA - 1}
_RT_CSTR_LOOP:
    MOV AL, [SI]
    MOV [DI], AL
    CMP AL, 0
    JE _RT_CSTR_END
    INC SI
    INC DI
    LOOP _RT_CSTR_LOOP
    MOV BYTE PTR [DI], 0
_RT_CSTR_END:
    POP DI
    POP SI
    POP CX
    POP AX
    RET
_RT_COPY_STR ENDP""".lstrip('\n'))

        if '_RT_CMP_STR' in self.rutinas:
            bloques.append("""
_RT_CMP_STR PROC
    PUSH BX
    PUSH SI
    PUSH DI
_RT_CMP_LOOP:
    MOV AL, [SI]
    MOV BL, [DI]
    CMP AL, BL
    JNE _RT_CMP_NEQ
    CMP AL, 0
    JE _RT_CMP_EQ
    INC SI
    INC DI
    JMP _RT_CMP_LOOP
_RT_CMP_EQ:
    MOV AX, 1
    JMP _RT_CMP_END
_RT_CMP_NEQ:
    XOR AX, AX
_RT_CMP_END:
    POP DI
    POP SI
    POP BX
    RET
_RT_CMP_STR ENDP""".lstrip('\n'))

        if '_RT_READ_STR' in self.rutinas:
            bloques.append(f"""
_RT_READ_STR PROC
    PUSH AX
    PUSH CX
    PUSH DX
    PUSH SI
    PUSH DI
    MOV BYTE PTR _rt_inbuf, {TAM_CADENA - 1}
    MOV BYTE PTR _rt_inbuf+1, 0
    LEA DX, _rt_inbuf
    MOV AH, 0Ah
    INT 21h
    CALL _RT_PRINT_NL
    XOR CX, CX
    MOV CL, _rt_inbuf+1
    LEA SI, _rt_inbuf+2
    CMP CX, 0
    JE _RT_RSTR_TERM
_RT_RSTR_COPY:
    MOV AL, [SI]
    MOV [DI], AL
    INC SI
    INC DI
    LOOP _RT_RSTR_COPY
_RT_RSTR_TERM:
    MOV BYTE PTR [DI], 0
    POP DI
    POP SI
    POP DX
    POP CX
    POP AX
    RET
_RT_READ_STR ENDP""".lstrip('\n'))

        if '_RT_READ_INT' in self.rutinas:
            bloques.append(f"""
_RT_READ_INT PROC
    PUSH BX
    PUSH CX
    PUSH DX
    PUSH SI
    MOV BYTE PTR _rt_inbuf, {TAM_CADENA - 1}
    MOV BYTE PTR _rt_inbuf+1, 0
    LEA DX, _rt_inbuf
    MOV AH, 0Ah
    INT 21h
    CALL _RT_PRINT_NL
    XOR CX, CX
    MOV CL, _rt_inbuf+1
    LEA SI, _rt_inbuf+2
    XOR AX, AX
    XOR BX, BX
_RT_RINT_SKIP:
    CMP CX, 0
    JE _RT_RINT_DONE
    MOV DL, [SI]
    CMP DL, ' '
    JE _RT_RINT_ADV
    CMP DL, 09h
    JNE _RT_RINT_SIGN
_RT_RINT_ADV:
    INC SI
    DEC CX
    JMP _RT_RINT_SKIP
_RT_RINT_SIGN:
    CMP DL, '-'
    JNE _RT_RINT_PLUS
    MOV BL, 1
    INC SI
    DEC CX
    JMP _RT_RINT_LOOP
_RT_RINT_PLUS:
    CMP DL, '+'
    JNE _RT_RINT_LOOP
    INC SI
    DEC CX
_RT_RINT_LOOP:
    CMP CX, 0
    JE _RT_RINT_APPLY
    MOV DL, [SI]
    CMP DL, '0'
    JB _RT_RINT_APPLY
    CMP DL, '9'
    JA _RT_RINT_APPLY
    PUSH BX
    MOV BX, 10
    PUSH DX
    MUL BX
    POP DX
    SUB DL, '0'
    XOR DH, DH
    ADD AX, DX
    POP BX
    INC SI
    DEC CX
    JMP _RT_RINT_LOOP
_RT_RINT_APPLY:
    CMP BL, 0
    JE _RT_RINT_DONE
    NEG AX
_RT_RINT_DONE:
    POP SI
    POP DX
    POP CX
    POP BX
    RET
_RT_READ_INT ENDP""".lstrip('\n'))

        if '_RT_READ_BOOL' in self.rutinas:
            bloques.append("""
_RT_READ_BOOL PROC
    PUSH SI
    PUSH DI
    LEA DI, _rt_boolbuf
    CALL _RT_READ_STR
    LEA SI, _rt_boolbuf
    LEA DI, _rt_str_true
    CALL _RT_CMP_STR
    CMP AX, 1
    JE _RT_RBOOL_END
    LEA SI, _rt_boolbuf
    MOV AL, [SI]
    CMP AL, '1'
    JNE _RT_RBOOL_ZERO
    CMP BYTE PTR [SI+1], 0
    JNE _RT_RBOOL_ZERO
    MOV AX, 1
    JMP _RT_RBOOL_END
_RT_RBOOL_ZERO:
    XOR AX, AX
_RT_RBOOL_END:
    POP DI
    POP SI
    RET
_RT_READ_BOOL ENDP""".lstrip('\n'))

        if '_RT_ERR_DIV0' in self.rutinas:
            bloques.append("""
_RT_ERR_DIV0 PROC
    LEA SI, _rt_msg_div0
    CALL _RT_PRINT_STR
    CALL _RT_PRINT_NL
    MOV AX, 4C01h
    INT 21h
_RT_ERR_DIV0 ENDP""".lstrip('\n'))

        return '\n\n'.join(bloques).splitlines() if bloques else []


def numerar_codigo(texto):
    lineas = texto.rstrip('\n').splitlines()
    ancho = max(1, len(str(len(lineas))))
    datos = [dict(linea=i, codigo=linea) for i, linea in enumerate(lineas, 1)]
    numerado = '\n'.join(f'{i:>{ancho}} | {linea}' for i, linea in enumerate(lineas, 1)) + '\n'
    return numerado, datos


def invalidar(carpeta, mensaje):
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / 'codigo_objeto.json').write_text(
        json.dumps(dict(exito=False, error=mensaje), ensure_ascii=False, indent=2),
        encoding='utf-8',
    )
    (carpeta / 'codigo_objeto.asm').write_text(f'; {mensaje}\n', encoding='utf-8')
    (carpeta / 'codigo_objeto.txt').write_text(f'{mensaje}\n', encoding='utf-8')


def generar_codigo_objeto(datos, tabla_simbolos=None):
    return GeneradorCodigoObjeto8086().generar(datos, tabla_simbolos=tabla_simbolos)


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--entrada', type=Path, default=RAIZ / 'optimizador/output/triplos_optimizados.json')
    cli.add_argument('--salida', type=Path, default=Path(__file__).parent / 'output')
    cli.add_argument('--simbolos', type=Path, default=None,
                     help='Ruta opcional a analisis.json o tabla de símbolos JSON.')
    args = cli.parse_args()

    entrada = args.entrada if args.entrada.is_absolute() else RAIZ / args.entrada
    salida = args.salida if args.salida.is_absolute() else RAIZ / args.salida
    ruta_simbolos = None
    if args.simbolos is not None:
        ruta_simbolos = args.simbolos if args.simbolos.is_absolute() else RAIZ / args.simbolos

    try:
        invalidar(salida, 'Generación de código objeto pendiente.')
        datos = json.loads(entrada.read_text(encoding='utf-8-sig'))
        simbolos = cargar_simbolos(ruta_simbolos) if ruta_simbolos is not None else None
        resultado = generar_codigo_objeto(datos, tabla_simbolos=simbolos)

        asm_texto = resultado['asm']
        numerado, lineas_json = numerar_codigo(asm_texto)

        reporte = dict(
            exito=True,
            arquitectura=resultado['arquitectura'],
            entrada=str(entrada),
            simbolos=str(ruta_simbolos) if ruta_simbolos else None,
            resumen=resultado['resumen'],
            tabla_datos=resultado['tabla_datos'],
            etiquetas=resultado['etiquetas'],
            advertencias=resultado['advertencias'],
            codigo_objeto=lineas_json,
        )

        (salida / 'codigo_objeto.asm').write_text(asm_texto, encoding='utf-8')
        (salida / 'codigo_objeto.txt').write_text(numerado, encoding='utf-8')
        (salida / 'codigo_objeto.json').write_text(
            json.dumps(reporte, ensure_ascii=False, indent=2),
            encoding='utf-8',
        )

        print('=== CÓDIGO OBJETO 8086 GENERADO ===')
        print(asm_texto, end='')
        r = resultado['resumen']
        print(
            f"Triplos: {r['triplos_entrada']} | Instrucciones MAIN: {r['instrucciones_main']} | "
            f"Líneas ASM: {r['total_lineas_asm']}"
        )
        for adv in resultado['advertencias']:
            print(f'Advertencia: {adv}')
        return 0
    except (OSError, UnicodeError, ValueError, TypeError, KeyError, IndexError) as error:
        invalidar(salida, str(error))
        print(f'Error: {error}')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
