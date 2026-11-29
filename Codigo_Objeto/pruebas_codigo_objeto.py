"""Suite de pruebas para el Generador de Código Objeto 8086.

Incluye:
1. Validador sintáctico de ensamblador 8086 puro (MASM/TASM/EMU8086).
2. Emulador fiel de CPU 8086 de 16 bits + interrupciones DOS INT 21h (02h, 0Ah, 4Ch).
3. Pruebas diferenciales sobre los triplos optimizados reales, progfte.txt, progfte1.txt,
   progfte2.txt (invalidación), casos límite, colisiones de registros y programas aleatorios.
"""
import json
from pathlib import Path
import random
import re
import subprocess
import sys
import tempfile

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from codigo3D.Codigo_triplos_indirectos_v2 import compilar, GeneradorTriplosIndirectosV2
from optimizador.Optimizador import optimizar, triplos as a_triplos
from Codigo_Objeto.GeneradorCodigoObjeto import generar_codigo_objeto, invalidar

REG16 = {'AX', 'BX', 'CX', 'DX', 'SI', 'DI', 'SP', 'BP', 'DS', 'ES', 'CS', 'SS'}
REG8 = {'AL', 'AH', 'BL', 'BH', 'CL', 'CH', 'DL', 'DH'}
REGS = REG16 | REG8

MNEMONICOS_8086 = {
    'MOV', 'LEA', 'ADD', 'SUB', 'IMUL', 'MUL', 'IDIV', 'DIV', 'CWD', 'NEG',
    'XOR', 'CMP', 'INC', 'DEC', 'PUSH', 'POP', 'CALL', 'RET', 'INT',
    'JMP', 'JE', 'JZ', 'JNE', 'JNZ', 'JG', 'JGE', 'JL', 'JLE', 'JA', 'JB', 'LOOP',
}

RESERVADAS_8086 = REGS | MNEMONICOS_8086 | {
    'DB', 'DW', 'DD', 'DUP', 'BYTE', 'WORD', 'PTR', 'PROC', 'ENDP', 'END',
    'MODEL', 'SMALL', 'STACK', 'DATA', 'CODE', 'OFFSET', 'SHORT', 'NEAR',
}


def s16(v):
    v &= 0xFFFF
    return v - 0x10000 if v >= 0x8000 else v


def u16(v):
    return v & 0xFFFF


def s8(v):
    v &= 0xFF
    return v - 0x100 if v >= 0x80 else v


def u8(v):
    return v & 0xFF


def parsear_inmediato(tok):
    tok = tok.strip()
    if tok == '@DATA':
        return ('DATA_SEG', 0)
    if len(tok) == 3 and tok[0] == "'" and tok[2] == "'":
        return ('IMM', ord(tok[1]))
    if re.fullmatch(r'[0-9][0-9A-Fa-f]*[Hh]', tok):
        return ('IMM', int(tok[:-1], 16))
    if re.fullmatch(r'-?[0-9]+', tok):
        return ('IMM', int(tok))
    return None


def parsear_lista_db(expr):
    """Parsea operandos de directiva DB incluyendo cadenas, números y N DUP(V)."""
    out = []
    i = 0
    n = len(expr)
    while i < n:
        while i < n and expr[i] in ' \t,':
            i += 1
        if i >= n:
            break
        if expr[i] == "'":
            j = expr.find("'", i + 1)
            if j < 0:
                raise AssertionError(f'Cadena DB sin cierre: {expr}')
            for ch in expr[i + 1:j]:
                out.append(ord(ch) & 0xFF)
            i = j + 1
        else:
            # Leer hasta coma fuera de paréntesis
            nivel = 0
            j = i
            while j < n and not (expr[j] == ',' and nivel == 0):
                if expr[j] == '(':
                    nivel += 1
                elif expr[j] == ')':
                    nivel -= 1
                j += 1
            item = expr[i:j].strip()
            m = re.fullmatch(r'([0-9]+)\s+DUP\s*\(\s*([^)]+)\s*\)', item, re.IGNORECASE)
            if m:
                cnt = int(m.group(1))
                val_tok = parsear_inmediato(m.group(2))
                if not val_tok or val_tok[0] != 'IMM':
                    raise AssertionError(f'Valor DUP inválido: {item}')
                out.extend([val_tok[1] & 0xFF] * cnt)
            else:
                val_tok = parsear_inmediato(item)
                if not val_tok or val_tok[0] != 'IMM':
                    raise AssertionError(f'Elemento DB inválido: {item}')
                out.append(val_tok[1] & 0xFF)
            i = j
    return out


class Simulador8086:
    """Valida sintaxis 8086 pura y ejecuta el archivo .asm línea a línea."""

    def __init__(self, asm_texto):
        self.asm_texto = asm_texto
        self.memoria = bytearray()
        self.simbolos_data = {}      # lower_name -> (offset, size)
        self.instrucciones = []      # lista de (linea_num, op, args)
        self.etiquetas_code = {}     # lower_name -> pc
        self.procs = {}              # lower_name -> pc
        self._ensamblar_y_validar()

    def _ensamblar_y_validar(self):
        lineas = self.asm_texto.splitlines()
        seccion = None
        proc_actual = None
        vio_model = vio_stack = vio_data = vio_code = vio_end = False
        ultimo_simbolo_data = None
        simbolos_vistos = set()

        for num, cruda in enumerate(lineas, 1):
            # Eliminar comentario fuera de comillas simples
            en_comilla = False
            corte = len(cruda)
            for idx, ch in enumerate(cruda):
                if ch == "'":
                    en_comilla = not en_comilla
                elif ch == ';' and not en_comilla:
                    corte = idx
                    break
            linea = cruda[:corte].strip()
            if not linea:
                continue

            arriba = linea.upper()
            if arriba.startswith('INCLUDE '):
                continue
            if arriba == '.MODEL SMALL':
                vio_model = True
                continue
            if arriba.startswith('.STACK '):
                vio_stack = True
                continue
            if arriba == '.DATA':
                vio_data = True
                seccion = 'DATA'
                continue
            if arriba == '.CODE':
                vio_code = True
                seccion = 'CODE'
                continue
            if arriba == 'END MAIN':
                vio_end = True
                seccion = 'END'
                continue

            if seccion == 'DATA':
                m_cont = re.fullmatch(r'DB\s+(.+)', linea, re.IGNORECASE)
                if m_cont and ultimo_simbolo_data is not None:
                    datos_b = parsear_lista_db(m_cont.group(1))
                    self.memoria.extend(datos_b)
                    continue
                m_decl = re.fullmatch(r'([A-Za-z_][A-Za-z0-9_]*)\s+(DB|DW)\s+(.+)', linea, re.IGNORECASE)
                if not m_decl:
                    raise AssertionError(f'Línea .DATA inválida ({num}): {linea}')
                nombre, tipo_d, expr = m_decl.group(1), m_decl.group(2).upper(), m_decl.group(3)
                if nombre.upper() in RESERVADAS_8086:
                    raise AssertionError(f'Colisión de símbolo .DATA con palabra reservada 8086: {nombre}')
                if nombre.lower() in simbolos_vistos:
                    raise AssertionError(f'Símbolo duplicado (sin distinguir mayúsculas): {nombre}')
                simbolos_vistos.add(nombre.lower())
                offset = len(self.memoria)
                if tipo_d == 'DW':
                    val = parsear_inmediato(expr)
                    if not val or val[0] != 'IMM':
                        raise AssertionError(f'Valor DW inválido ({num}): {expr}')
                    v16 = u16(val[1])
                    self.memoria.extend([v16 & 0xFF, (v16 >> 8) & 0xFF])
                    self.simbolos_data[nombre.lower()] = (offset, 2)
                else:
                    datos_b = parsear_lista_db(expr)
                    self.memoria.extend(datos_b)
                    self.simbolos_data[nombre.lower()] = (offset, 1)
                ultimo_simbolo_data = nombre.lower()
                continue

            if seccion == 'CODE':
                m_proc = re.fullmatch(r'([A-Za-z_][A-Za-z0-9_]*)\s+PROC', linea, re.IGNORECASE)
                if m_proc:
                    if proc_actual is not None:
                        raise AssertionError(f'PROC anidado en línea {num}: {linea}')
                    nombre = m_proc.group(1)
                    if nombre.lower() in simbolos_vistos:
                        raise AssertionError(f'Nombre de PROC duplicado: {nombre}')
                    simbolos_vistos.add(nombre.lower())
                    proc_actual = nombre.lower()
                    self.procs[proc_actual] = len(self.instrucciones)
                    self.etiquetas_code[proc_actual] = len(self.instrucciones)
                    continue
                m_endp = re.fullmatch(r'([A-Za-z_][A-Za-z0-9_]*)\s+ENDP', linea, re.IGNORECASE)
                if m_endp:
                    if proc_actual != m_endp.group(1).lower():
                        raise AssertionError(f'ENDP no coincide con PROC en línea {num}: {linea}')
                    proc_actual = None
                    continue
                if linea.endswith(':'):
                    etiq = linea[:-1].strip()
                    if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', etiq):
                        raise AssertionError(f'Etiqueta inválida en línea {num}: {etiq}')
                    if etiq.lower() in self.etiquetas_code:
                        raise AssertionError(f'Etiqueta duplicada en línea {num}: {etiq}')
                    self.etiquetas_code[etiq.lower()] = len(self.instrucciones)
                    continue

                if proc_actual is None:
                    raise AssertionError(f'Instrucción fuera de PROC en línea {num}: {linea}')
                partes = linea.split(None, 1)
                op = partes[0].upper()
                if op not in MNEMONICOS_8086:
                    raise AssertionError(f'Instrucción no permitida en 8086 puro (línea {num}): {op}')
                args_str = partes[1] if len(partes) > 1 else ''
                args = self._dividir_args(args_str)
                self._validar_instruccion_8086(num, op, args)
                self.instrucciones.append((num, op, args))
                continue

            raise AssertionError(f'Línea inesperada fuera de sección ({num}): {linea}')

        assert vio_model and vio_stack and vio_data and vio_code and vio_end, \
            'Faltan directivas obligatorias (.MODEL SMALL, .STACK, .DATA, .CODE, END MAIN).'
        assert proc_actual is None, f'PROC sin cerrar: {proc_actual}'
        assert 'main' in self.procs, 'Falta procedimiento MAIN.'

        # Validar que todos los destinos de salto y CALL existan
        saltos = {'JMP', 'JE', 'JZ', 'JNE', 'JNZ', 'JG', 'JGE', 'JL', 'JLE', 'JA', 'JB', 'LOOP', 'CALL'}
        for num, op, args in self.instrucciones:
            if op in saltos:
                dest = args[0].lower()
                if dest not in self.etiquetas_code:
                    raise AssertionError(f'Destino inexistente {args[0]} en línea {num}.')

    @staticmethod
    def _dividir_args(s):
        if not s.strip():
            return []
        args, buf, en_comilla = [], [], False
        for ch in s:
            if ch == "'":
                en_comilla = not en_comilla
                buf.append(ch)
            elif ch == ',' and not en_comilla:
                args.append(''.join(buf).strip())
                buf = []
            else:
                buf.append(ch)
        if buf:
            args.append(''.join(buf).strip())
        return args

    def _validar_instruccion_8086(self, num, op, args):
        # Reglas estrictas de 8086 puro (sin extensiones 186/286/386).
        if op in {'IMUL', 'MUL', 'IDIV', 'DIV'}:
            if len(args) != 1 or parsear_inmediato(args[0]) is not None:
                raise AssertionError(f'8086 puro exige 1 operando registro/memoria en {op} (línea {num}).')
        elif op == 'PUSH':
            if len(args) != 1 or parsear_inmediato(args[0]) is not None:
                raise AssertionError(f'8086 puro no admite PUSH inmediato (línea {num}).')
        elif op in {'CWD', 'RET'}:
            if args:
                raise AssertionError(f'{op} no espera argumentos (línea {num}).')

    def ejecutar(self, entradas=(), max_pasos=200000):
        mem = bytearray(self.memoria)
        regs = dict(AX=0, BX=0, CX=0, DX=0, SI=0, DI=0, SP=0x0100, BP=0, DS=0, ES=0)
        flags = dict(ZF=0, SF=0, OF=0, CF=0)
        pila = []
        pc = self.procs['main']
        cola_in = list(entradas)
        salida_bytes = bytearray()
        ignorar_nl_lectura = 0  # Consume el CRLF de salto de línea tras INT 21h/0Ah
        codigo_salida = None

        def leer_reg(r):
            r = r.upper()
            if r in REG16:
                return regs[r]
            base = r[0] + 'X'
            return (regs[base] >> 8) & 0xFF if r[1] == 'H' else regs[base] & 0xFF

        def escribir_reg(r, val):
            r = r.upper()
            if r in REG16:
                regs[r] = u16(val)
            else:
                base = r[0] + 'X'
                if r[1] == 'H':
                    regs[base] = (regs[base] & 0x00FF) | ((val & 0xFF) << 8)
                else:
                    regs[base] = (regs[base] & 0xFF00) | (val & 0xFF)

        def resolver_dir(expr):
            expr = re.sub(r'^(BYTE|WORD)\s+PTR\s+', '', expr, flags=re.IGNORECASE).strip()
            m_br = re.fullmatch(r'\[\s*(SI|DI|BX)(?:\s*\+\s*([0-9]+))?\s*\]', expr, re.IGNORECASE)
            if m_br:
                base = leer_reg(m_br.group(1))
                disp = int(m_br.group(2)) if m_br.group(2) else 0
                return base + disp
            m_sym = re.fullmatch(r'([A-Za-z_][A-Za-z0-9_]*)(?:\s*\+\s*([0-9]+))?', expr)
            if m_sym and m_sym.group(1).lower() in self.simbolos_data:
                off, _ = self.simbolos_data[m_sym.group(1).lower()]
                disp = int(m_sym.group(2)) if m_sym.group(2) else 0
                return off + disp
            raise AssertionError(f'Dirección de memoria no reconocida: {expr}')

        def tam_operando(expr):
            u = expr.upper()
            if u in REG8 or u.startswith('BYTE PTR '):
                return 1
            if u in REG16 or u.startswith('WORD PTR '):
                return 2
            m_sym = re.fullmatch(r'([A-Za-z_][A-Za-z0-9_]*)(?:\s*\+\s*[0-9]+)?', expr)
            if m_sym and m_sym.group(1).lower() in self.simbolos_data:
                return self.simbolos_data[m_sym.group(1).lower()][1]
            return None

        def leer_op(expr, tam_esperado=None):
            u = expr.upper()
            if u in REGS:
                return leer_reg(u), (1 if u in REG8 else 2)
            imm = parsear_inmediato(expr)
            if imm is not None:
                v = imm[1]
                t = tam_esperado or 2
                return (u8(v) if t == 1 else u16(v)), t
            addr = resolver_dir(expr)
            t = tam_operando(expr) or tam_esperado or 2
            if t == 1:
                return mem[addr], 1
            return mem[addr] | (mem[addr + 1] << 8), 2

        def escribir_op(expr, val, tam_esperado=None):
            u = expr.upper()
            if u in REGS:
                escribir_reg(u, val)
                return
            addr = resolver_dir(expr)
            t = tam_operando(expr) or tam_esperado or 2
            if t == 1:
                mem[addr] = u8(val)
            else:
                v16 = u16(val)
                mem[addr] = v16 & 0xFF
                mem[addr + 1] = (v16 >> 8) & 0xFF

        def actualizar_flags_sub(a, b, tam):
            if tam == 1:
                res = u8(a - b)
                flags['ZF'] = int(res == 0)
                flags['SF'] = int((res & 0x80) != 0)
                flags['CF'] = int(u8(a) < u8(b))
                flags['OF'] = int(((a ^ b) & (a ^ res) & 0x80) != 0)
                return res
            res = u16(a - b)
            flags['ZF'] = int(res == 0)
            flags['SF'] = int((res & 0x8000) != 0)
            flags['CF'] = int(u16(a) < u16(b))
            flags['OF'] = int(((a ^ b) & (a ^ res) & 0x8000) != 0)
            return res

        def actualizar_flags_add(a, b, tam):
            if tam == 1:
                tot = u8(a) + u8(b)
                res = u8(tot)
                flags['ZF'] = int(res == 0)
                flags['SF'] = int((res & 0x80) != 0)
                flags['CF'] = int(tot > 0xFF)
                flags['OF'] = int((~(a ^ b) & (a ^ res) & 0x80) != 0)
                return res
            tot = u16(a) + u16(b)
            res = u16(tot)
            flags['ZF'] = int(res == 0)
            flags['SF'] = int((res & 0x8000) != 0)
            flags['CF'] = int(tot > 0xFFFF)
            flags['OF'] = int((~(a ^ b) & (a ^ res) & 0x8000) != 0)
            return res

        pasos = 0
        while pc < len(self.instrucciones):
            pasos += 1
            if pasos > max_pasos:
                raise RuntimeError('Límite de pasos superado en el simulador 8086.')
            num, op, args = self.instrucciones[pc]
            pc += 1

            if op == 'MOV':
                t_dest = tam_operando(args[0])
                val, t_src = leer_op(args[1], t_dest)
                escribir_op(args[0], val, t_dest or t_src)
            elif op == 'LEA':
                addr = resolver_dir(args[1])
                escribir_reg(args[0], addr)
            elif op == 'ADD':
                t = tam_operando(args[0]) or 2
                a, _ = leer_op(args[0], t)
                b, _ = leer_op(args[1], t)
                escribir_op(args[0], actualizar_flags_add(a, b, t), t)
            elif op == 'SUB':
                t = tam_operando(args[0]) or 2
                a, _ = leer_op(args[0], t)
                b, _ = leer_op(args[1], t)
                escribir_op(args[0], actualizar_flags_sub(a, b, t), t)
            elif op == 'CMP':
                t = tam_operando(args[0]) or tam_operando(args[1]) or 2
                a, _ = leer_op(args[0], t)
                b, _ = leer_op(args[1], t)
                actualizar_flags_sub(a, b, t)
            elif op == 'XOR':
                t = tam_operando(args[0]) or 2
                a, _ = leer_op(args[0], t)
                b, _ = leer_op(args[1], t)
                res = (a ^ b) & (0xFF if t == 1 else 0xFFFF)
                escribir_op(args[0], res, t)
                flags['ZF'] = int(res == 0)
                flags['SF'] = int((res & (0x80 if t == 1 else 0x8000)) != 0)
                flags['OF'] = 0
                flags['CF'] = 0
            elif op == 'NEG':
                t = tam_operando(args[0]) or 2
                a, _ = leer_op(args[0], t)
                escribir_op(args[0], actualizar_flags_sub(0, a, t), t)
            elif op == 'INC':
                t = tam_operando(args[0]) or 2
                a, _ = leer_op(args[0], t)
                cf_prev = flags['CF']
                escribir_op(args[0], actualizar_flags_add(a, 1, t), t)
                flags['CF'] = cf_prev
            elif op == 'DEC':
                t = tam_operando(args[0]) or 2
                a, _ = leer_op(args[0], t)
                cf_prev = flags['CF']
                escribir_op(args[0], actualizar_flags_sub(a, 1, t), t)
                flags['CF'] = cf_prev
            elif op == 'CWD':
                regs['DX'] = 0xFFFF if (regs['AX'] & 0x8000) else 0x0000
            elif op == 'IMUL':
                b, _ = leer_op(args[0], 2)
                prod = s16(regs['AX']) * s16(b)
                regs['AX'] = prod & 0xFFFF
                regs['DX'] = (prod >> 16) & 0xFFFF
            elif op == 'MUL':
                b, _ = leer_op(args[0], 2)
                prod = u16(regs['AX']) * u16(b)
                regs['AX'] = prod & 0xFFFF
                regs['DX'] = (prod >> 16) & 0xFFFF
            elif op == 'IDIV':
                b, _ = leer_op(args[0], 2)
                divisor = s16(b)
                if divisor == 0:
                    raise ZeroDivisionError(f'INT 0 (IDIV entre cero) en línea {num}.')
                dividendo = (s16(regs['DX']) << 16) | u16(regs['AX'])
                # En 8086 IDIV trunca hacia cero.
                q = int(dividendo / divisor)
                r = dividendo - q * divisor
                regs['AX'] = u16(q)
                regs['DX'] = u16(r)
            elif op == 'DIV':
                b, _ = leer_op(args[0], 2)
                divisor = u16(b)
                if divisor == 0:
                    raise ZeroDivisionError(f'INT 0 (DIV entre cero) en línea {num}.')
                dividendo = (u16(regs['DX']) << 16) | u16(regs['AX'])
                regs['AX'] = u16(dividendo // divisor)
                regs['DX'] = u16(dividendo % divisor)
            elif op == 'PUSH':
                v, _ = leer_op(args[0], 2)
                pila.append(u16(v))
                regs['SP'] = u16(regs['SP'] - 2)
            elif op == 'POP':
                assert pila, f'Underflow de pila en línea {num}.'
                v = pila.pop()
                regs['SP'] = u16(regs['SP'] + 2)
                escribir_op(args[0], v, 2)
            elif op == 'CALL':
                pila.append(pc)
                regs['SP'] = u16(regs['SP'] - 2)
                pc = self.etiquetas_code[args[0].lower()]
            elif op == 'RET':
                assert pila, f'RET con pila vacía en línea {num}.'
                pc = pila.pop()
                regs['SP'] = u16(regs['SP'] + 2)
            elif op == 'JMP':
                pc = self.etiquetas_code[args[0].lower()]
            elif op in {'JE', 'JZ'}:
                if flags['ZF'] == 1:
                    pc = self.etiquetas_code[args[0].lower()]
            elif op in {'JNE', 'JNZ'}:
                if flags['ZF'] == 0:
                    pc = self.etiquetas_code[args[0].lower()]
            elif op == 'JG':
                if flags['ZF'] == 0 and flags['SF'] == flags['OF']:
                    pc = self.etiquetas_code[args[0].lower()]
            elif op == 'JGE':
                if flags['SF'] == flags['OF']:
                    pc = self.etiquetas_code[args[0].lower()]
            elif op == 'JL':
                if flags['SF'] != flags['OF']:
                    pc = self.etiquetas_code[args[0].lower()]
            elif op == 'JLE':
                if flags['ZF'] == 1 or flags['SF'] != flags['OF']:
                    pc = self.etiquetas_code[args[0].lower()]
            elif op == 'JA':
                if flags['CF'] == 0 and flags['ZF'] == 0:
                    pc = self.etiquetas_code[args[0].lower()]
            elif op == 'JB':
                if flags['CF'] == 1:
                    pc = self.etiquetas_code[args[0].lower()]
            elif op == 'LOOP':
                regs['CX'] = u16(regs['CX'] - 1)
                if regs['CX'] != 0:
                    pc = self.etiquetas_code[args[0].lower()]
            elif op == 'INT':
                vector = parsear_inmediato(args[0])[1]
                assert vector == 0x21, f'Interrupción no soportada: {args[0]}'
                ah = leer_reg('AH')
                if ah == 0x02:
                    ch_b = leer_reg('DL')
                    if ignorar_nl_lectura == 2 and ch_b == 0x0D:
                        ignorar_nl_lectura = 1
                    elif ignorar_nl_lectura == 1 and ch_b == 0x0A:
                        ignorar_nl_lectura = 0
                    else:
                        ignorar_nl_lectura = 0
                        salida_bytes.append(ch_b)
                elif ah == 0x0A:
                    dx = regs['DX']
                    max_len = mem[dx]
                    texto = str(cola_in.pop(0)) if cola_in else ''
                    raw = texto.encode('cp850', errors='replace')[:max(0, max_len - 1)]
                    mem[dx + 1] = len(raw)
                    for idx_b, b_val in enumerate(raw):
                        mem[dx + 2 + idx_b] = b_val
                    mem[dx + 2 + len(raw)] = 0x0D
                    ignorar_nl_lectura = 2
                elif ah == 0x4C:
                    codigo_salida = leer_reg('AL')
                    break
                else:
                    raise AssertionError(f'Función DOS INT 21h AH={ah:02Xh} no soportada.')
            else:
                raise AssertionError(f'Operación no implementada: {op}')

        assert codigo_salida is not None, 'El programa terminó sin INT 21h / AH=4Ch.'
        if codigo_salida == 0:
            assert not pila and regs['SP'] == 0x0100, f'Desbalance de pila al salir: SP={regs["SP"]:04Xh}'

        texto_salida = salida_bytes.decode('cp850', errors='replace')
        lineas_salida = texto_salida.replace('\r\n', '\n').rstrip('\n').split('\n') if texto_salida else []
        return dict(codigo_salida=codigo_salida, lineas=lineas_salida, pasos=pasos)


def ejecutar_referencia_16bit(datos_triplos, tipos_simbolos, entradas=()):
    """Intérprete de referencia con semántica 8086 de 16 bits (valores iniciales 0 / '')."""
    memoria = {}
    for nombre, tipo in (tipos_simbolos or {}).items():
        memoria[nombre] = '' if tipo == 'cad' else (False if tipo == 'bool' else 0)
    temporales = {}
    lecturas = iter(entradas)
    salidas = []

    def val(s):
        if s.startswith('['):
            return temporales[int(s[1:-1])]
        if s.startswith('"'):
            return s[1:-1]
        if s in ('verdadero', 'falso'):
            return s == 'verdadero'
        if re.fullmatch(r'-?[0-9]+', s):
            return s16(int(s))
        return memoria.get(s, 0)

    ts = datos_triplos['triplos']
    pc = 0
    while pc < len(ts):
        t = ts[pc]
        op, a, b = t['op'], t['arg1'], t['arg2']
        if op == '=':
            memoria[b] = val(a)
        elif op == 'COPIA':
            temporales[pc] = val(a)
        elif op == 'NEG':
            temporales[pc] = s16(-val(a))
        elif op == 'LEER':
            crudo = str(next(lecturas))
            tipo = (tipos_simbolos or {}).get(a)
            if tipo == 'cad' or isinstance(memoria.get(a), str):
                memoria[a] = crudo
            elif tipo == 'bool' or isinstance(memoria.get(a), bool):
                memoria[a] = crudo in ('verdadero', '1')
            else:
                memoria[a] = s16(int(crudo.strip() or '0'))
        elif op == 'IMPRIMIR':
            v = val(a)
            if isinstance(v, bool):
                salidas.append('verdadero' if v else 'falso')
            else:
                salidas.append(str(v))
        elif op == 'JMP':
            pc = b
            continue
        elif op == 'JMPF':
            if not val(a):
                pc = b
                continue
        elif op == 'DIV':
            x, y = val(a), val(b)
            if y == 0:
                salidas.append('Error en tiempo de ejecucion: division entre cero')
                return dict(codigo_salida=1, lineas=salidas)
            temporales[pc] = s16(int(x / y))
        else:
            x, y = val(a), val(b)
            temporales[pc] = {
                'MAS': lambda: s16(x + y),
                'MENOS': lambda: s16(x - y),
                'MUL': lambda: s16(x * y),
                'MAYOR': lambda: x > y,
                'MENOR': lambda: x < y,
                'IGUAL': lambda: x == y,
            }[op]()
        pc += 1
    return dict(codigo_salida=0, lineas=salidas)


def programa(decl, cuerpo):
    return f'programa p declarar {decl} inicio {cuerpo} fin'


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    resultados = []

    def registrar(nombre, ok, detalle=''):
        resultados.append(dict(caso=nombre, cumple=bool(ok), detalle=detalle))
        if not ok:
            print(f'[FALLO] {nombre}: {detalle}')

    def probar_fuente(nombre, fuente, entradas=(), esperar_exit=None, verificar_sin_simbolos=False):
        r = compilar(fuente)
        assert r['exito'], f'{nombre}: fallo compilación V2: {r["errores"]}'
        g = GeneradorTriplosIndirectosV2()
        g.generar(r['ast'])
        original = dict(
            exito=True,
            indirectos=g.indirectos,
            triplos=[dict(indice=i, op=o, arg1=a, arg2=b) for i, (o, a, b) in enumerate(g.triplos)],
        )
        opt = optimizar(original, reducir_fuerza=True)
        triplos_opt = a_triplos(opt['instrucciones'])
        ref = ejecutar_referencia_16bit(triplos_opt, r['tabla_simbolos'], entradas)

        modos = [('con_simbolos', r['tabla_simbolos'])]
        if verificar_sin_simbolos:
            modos.append(('solo_triplos', None))

        for etiqueta_modo, tabla in modos:
            gen = generar_codigo_objeto(triplos_opt, tabla_simbolos=tabla)
            sim = Simulador8086(gen['asm'])
            eje = sim.ejecutar(entradas)
            ok = (eje['codigo_salida'] == ref['codigo_salida'] and eje['lineas'] == ref['lineas'])
            if esperar_exit is not None:
                ok &= (eje['codigo_salida'] == esperar_exit)
            registrar(
                f'{nombre} [{etiqueta_modo}]',
                ok,
                f'ref={ref} asm={dict(codigo_salida=eje["codigo_salida"], lineas=eje["lineas"])}',
            )

    # 1. Prueba directa sobre el archivo actual optimizador/output/triplos_optimizados.json
    ruta_opt = RAIZ / 'optimizador/output/triplos_optimizados.json'
    datos_actuales = json.loads(ruta_opt.read_text(encoding='utf-8-sig'))
    gen_actual = generar_codigo_objeto(datos_actuales)
    sim_actual = Simulador8086(gen_actual['asm'])
    eje_actual = sim_actual.ejecutar(('3', 'Hola desde 8086'))
    # En progfte.txt: imprime 44, lee x=3 -> 3*256/4=192, imprime 192, lee yu -> imprime yu, luego y=0,z=0 -> 5/0 -> error div0
    esperado_actual = ['44', '192', 'Hola desde 8086', 'Error en tiempo de ejecucion: division entre cero']
    registrar(
        'JSON actual optimizador/output/triplos_optimizados.json (sin --simbolos)',
        eje_actual['codigo_salida'] == 1 and eje_actual['lineas'] == esperado_actual,
        f'obtenido={eje_actual}',
    )

    # 2. Casos dirigidos cubriendo todos los operadores, tipos y trampas de 8086
    casos_dirigidos = [
        ('Aritmetica basica', 'ent x, y;', 'leer(x); leer(y); imprimir(x+y); imprimir(x-y); imprimir(x*y); imprimir(x/y);', ('15', '4'), 0, True),
        ('Enteros negativos y menos unario', 'ent a, b=2, c=3;', 'a = b * -c + b * -c; imprimir(a); leer(a); imprimir(-a);', ('-45',), 0, True),
        ('Extremo 16 bits -32768 y 32767', 'ent a, b;', 'leer(a); leer(b); imprimir(a); imprimir(b);', ('-32768', '32767'), 0, True),
        ('Cero y suma identidad', 'ent x;', 'leer(x); imprimir(x); imprimir(0);', ('0',), 0, True),
        ('Division por cero literal', 'ent x;', 'imprimir("antes"); x = 1 / 0; imprimir("despues");', (), 1, True),
        ('Division por cero variable', 'ent x, y;', 'leer(x); y = 10 / x; imprimir(y);', ('0',), 1, True),
        ('Cadenas especiales ($ comilla vacia)', 'cad a="Precio $100", b="", c="a\'b";', 'imprimir(a); imprimir(b); imprimir(c);', (), 0, True),
        ('Copia por valor de cadenas', 'cad s1="uno", s2;', 's2 = s1; leer(s1); imprimir(s2); imprimir(s1);', ('dos',), 0, True),
        ('Igualdad de cadenas (si/no)', 'cad s;', 'leer(s); si (s == "Ana") entonces imprimir("igual"); sino imprimir("distinta"); fin', ('Ana',), 0, True),
        ('Igualdad de cadenas distinta', 'cad s;', 'leer(s); si (s == "Ana") entonces imprimir("igual"); sino imprimir("distinta"); fin', ('Luis',), 0, True),
        ('Booleanos lectura impresion igualdad', 'bool b=verdadero, c=falso;', 'imprimir(b); imprimir(c); leer(b); si (b == verdadero) entonces imprimir("SI"); sino imprimir("NO"); fin', ('verdadero',), 0, True),
        ('Booleanos lectura falso', 'bool b=verdadero;', 'leer(b); imprimir(b);', ('falso',), 0, True),
        ('Colision con registros y mnemonicos 8086', 'ent ax, bx, di, sp, div, mov, end, x, X;', 'ax=3; bx=4; di=ax+bx; sp=di*2; div=sp-1; mov=div/3; end=mov+1; x=10; X=20; imprimir(end); imprimir(x+X);', (), 0, True),
        ('Bloque SI grande (>127 bytes ASM)', 'ent x;', 'leer(x); si (x > 0) entonces ' + ' '.join(f'x = x + {k}; imprimir(x);' for k in range(1, 25)) + ' sino imprimir("neg"); fin imprimir(x);', ('-5',), 0, True),
        ('Bloque SI grande rama verdadera', 'ent x;', 'leer(x); si (x > 0) entonces ' + ' '.join(f'x = x + {k}; imprimir(x);' for k in range(1, 25)) + ' sino imprimir("neg"); fin imprimir(x);', ('1',), 0, True),
    ]
    for nombre, d, c, ent, code_exp, sin_sim in casos_dirigidos:
        probar_fuente(nombre, programa(d, c), ent, esperar_exit=code_exp, verificar_sin_simbolos=sin_sim)

    # 3. progfte1.txt con distintas rutas de ejecución
    fuente_1 = (RAIZ / 'progfte1.txt').read_text(encoding='utf-8-sig')
    probar_fuente('progfte1.txt (Ana, 3, verdadero)', fuente_1, ('Ana', '3', 'verdadero'), esperar_exit=0, verificar_sin_simbolos=True)
    probar_fuente('progfte1.txt (Luis, 10, falso)', fuente_1, ('Luis', '10', 'falso'), esperar_exit=0, verificar_sin_simbolos=True)
    probar_fuente('progfte1.txt (Ana, 0, verdadero)', fuente_1, ('Ana', '0', 'verdadero'), esperar_exit=0, verificar_sin_simbolos=True)

    # 4. 50 programas aleatorios (aritmética 16-bit + condicionales)
    rng = random.Random(20261122)
    for idx in range(50):
        cuerpo = ['leer(a);']
        for j in range(8):
            v = rng.choice(['a', 'b', 'c'])
            x = rng.choice(['a', 'b', 'c', '1', '2', '3', '-2'])
            y = rng.choice(['1', '2', '3', '4', '-3'])
            op = rng.choice(['+', '-', '*', '/'])
            if j % 3 == 0:
                cuerpo.append(
                    f'si (a > {rng.randint(-5, 5)}) entonces {v} = {x} {op} {y}; '
                    f'sino {v} = {rng.randint(-5, 5)}; fin'
                )
            else:
                cuerpo.append(f'{v} = {x} {op} {y};')
            if j % 4 == 0:
                cuerpo.append(f'imprimir({v});')
        cuerpo.append('imprimir(a); imprimir(b); imprimir(c);')
        probar_fuente(
            f'Aleatorio {idx}',
            programa('ent a, b=2, c=3;', ' '.join(cuerpo)),
            (str(rng.randint(-6, 6)),),
            esperar_exit=0,
            verificar_sin_simbolos=True,
        )

    # 5. Entradas inválidas (deben rechazarse con ValueError)
    entradas_invalidas = [
        ('exito=false', dict(exito=False, indirectos=[], triplos=[])),
        ('indirectos rotos', dict(exito=True, indirectos=[1], triplos=[dict(indice=0, op='IMPRIMIR', arg1='1', arg2='')])),
        ('entero fuera de 16 bits', dict(exito=True, indirectos=[0], triplos=[dict(indice=0, op='IMPRIMIR', arg1='40000', arg2='')])),
        ('salto fuera de rango', dict(exito=True, indirectos=[0], triplos=[dict(indice=0, op='JMP', arg1='', arg2=5)])),
        ('conflicto de tipos', dict(exito=True, indirectos=[0, 1], triplos=[
            dict(indice=0, op='=', arg1='"hola"', arg2='x'),
            dict(indice=1, op='MAS', arg1='x', arg2='1'),
        ])),
    ]
    for nombre, payload in entradas_invalidas:
        try:
            generar_codigo_objeto(payload)
            registrar(f'Rechazo entrada inválida: {nombre}', False, 'No lanzó ValueError')
        except ValueError:
            registrar(f'Rechazo entrada inválida: {nombre}', True, 'Rechazada correctamente')

    # 6. Prueba de integración del pipeline completo (CompilarObjeto.py) con éxito y fallo (progfte2.txt)
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        p_ok = subprocess.run(
            [sys.executable, '-X', 'utf8', '-B', str(RAIZ / 'Codigo_Objeto/CompilarObjeto.py'),
             '--fuente', str(RAIZ / 'progfte1.txt'),
             '--intermedio', str(tmp / 'inter'),
             '--optimizado', str(tmp / 'opt'),
             '--salida', str(tmp / 'obj')],
            capture_output=True, text=True, encoding='utf-8',
        )
        asm_pipe = (tmp / 'obj/codigo_objeto.asm').read_text(encoding='utf-8')
        rep_pipe = json.loads((tmp / 'obj/codigo_objeto.json').read_text(encoding='utf-8'))
        sim_pipe = Simulador8086(asm_pipe).ejecutar(('Ana', '2', 'verdadero'))
        registrar(
            'Pipeline completo CompilarObjeto.py con progfte1.txt',
            p_ok.returncode == 0 and rep_pipe['exito'] is True and sim_pipe['codigo_salida'] == 0,
            f'rc={p_ok.returncode} exit={sim_pipe["codigo_salida"]}',
        )

        p_err = subprocess.run(
            [sys.executable, '-X', 'utf8', '-B', str(RAIZ / 'Codigo_Objeto/CompilarObjeto.py'),
             '--fuente', str(RAIZ / 'progfte2.txt'),
             '--intermedio', str(tmp / 'inter'),
             '--optimizado', str(tmp / 'opt'),
             '--salida', str(tmp / 'obj')],
            capture_output=True, text=True, encoding='utf-8',
        )
        rep_err = json.loads((tmp / 'obj/codigo_objeto.json').read_text(encoding='utf-8'))
        registrar(
            'Invalidación en error semántico (progfte2.txt)',
            p_err.returncode != 0 and rep_err['exito'] is False,
            f'rc={p_err.returncode} rep={rep_err}',
        )

    aprobadas = sum(1 for r in resultados if r['cumple'])
    informe = dict(total=len(resultados), aprobadas=aprobadas, pruebas=resultados)
    (Path(__file__).parent / 'resultados_pruebas.json').write_text(
        json.dumps(informe, ensure_ascii=False, indent=2),
        encoding='utf-8',
    )
    print(f'Pruebas código objeto 8086: {aprobadas}/{len(resultados)} aprobadas.')
    return 0 if aprobadas == len(resultados) else 1


if __name__ == '__main__':
    raise SystemExit(main())
