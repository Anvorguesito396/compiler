; =========================================================================
; Código objeto generado automáticamente - Arquitectura 8086 (16 bits)
; Compatible con MASM / TASM / EMU8086 (.MODEL SMALL, DOS INT 21h)
; =========================================================================
.MODEL SMALL
.STACK 100h

.DATA
    ; Variables del programa
    var_yu DB 128 DUP(0)
    var_x DW 0
    var_y DW 0
    var_z DW 0
    var_t DW 0
    ; Temporales de triplos
    tmp_5 DW 0
    tmp_6 DW 0
    tmp_11 DW 0
    tmp_14 DW 0
    tmp_15 DW 0
    tmp_16 DW 0
    tmp_17 DW 0
    tmp_19 DW 0
    tmp_24 DW 0
    ; Literales de cadena (ASCIIZ)
    str_0 DB 'Hola mundo', 0
    str_1 DB 'Es mayor que 5', 0
    str_2 DB 'no es mayor que 5', 0
    ; Datos auxiliares de rutinas runtime
    _rt_msg_div0 DB 'Error en tiempo de ejecucion: division entre cero', 0
    _rt_inbuf DB 127, 0, 128 DUP(0)

.CODE
MAIN PROC
    MOV AX, @DATA
    MOV DS, AX
    MOV ES, AX

    ; [0] yu = "Hola mundo"
    LEA SI, str_0
    LEA DI, var_yu
    CALL _RT_COPY_STR
    ; [1] x = 36
    MOV AX, 36
    MOV var_x, AX
    ; [2] x = 44
    MOV AX, 44
    MOV var_x, AX
    ; [3] imprimir x
    MOV AX, var_x
    CALL _RT_PRINT_INT
    CALL _RT_PRINT_NL
    ; [4] leer x
    CALL _RT_READ_INT
    MOV var_x, AX
    ; [5] [5] = x * 256
    MOV AX, var_x
    MOV BX, 256
    IMUL BX
    MOV tmp_5, AX
    ; [6] [6] = [5] / 4
    MOV AX, tmp_5
    CWD
    MOV BX, 4
    IDIV BX
    MOV tmp_6, AX
    ; [7] x = [6]
    MOV AX, tmp_6
    MOV var_x, AX
    ; [8] imprimir x
    MOV AX, var_x
    CALL _RT_PRINT_INT
    CALL _RT_PRINT_NL
    ; [9] leer yu
    LEA DI, var_yu
    CALL _RT_READ_STR
    ; [10] imprimir yu
    LEA SI, var_yu
    CALL _RT_PRINT_STR
    CALL _RT_PRINT_NL
    ; [11] [11] = y + z
    MOV AX, var_y
    ADD AX, var_z
    MOV tmp_11, AX
    ; [12] x = [11]
    MOV AX, tmp_11
    MOV var_x, AX
    ; [13] t = x
    MOV AX, var_x
    MOV var_t, AX
    ; [14] [14] = 4 * t
    MOV AX, 4
    MOV BX, var_t
    IMUL BX
    MOV tmp_14, AX
    ; [15] [15] = 5 / t
    MOV AX, 5
    CWD
    MOV BX, var_t
    CMP BX, 0
    JNE _DIV_OK_15
    CALL _RT_ERR_DIV0
_DIV_OK_15:
    IDIV BX
    MOV tmp_15, AX
    ; [16] [16] = [14] - [15]
    MOV AX, tmp_14
    SUB AX, tmp_15
    MOV tmp_16, AX
    ; [17] [17] = [16] + t
    MOV AX, tmp_16
    ADD AX, var_t
    MOV tmp_17, AX
    ; [18] z = [17]
    MOV AX, tmp_17
    MOV var_z, AX
    ; [19] [19] = x > 5
    MOV AX, var_x
    MOV BX, 5
    CMP AX, BX
    MOV AX, 1
    JG _CMP_T_19
    XOR AX, AX
_CMP_T_19:
    MOV tmp_19, AX
    ; [20] ifFalse [19] goto L23
    MOV AX, tmp_19
    CMP AX, 0
    JNE _NO_JMPF_20
    JMP L23
_NO_JMPF_20:
    ; [21] imprimir "Es mayor que 5"
    LEA SI, str_1
    CALL _RT_PRINT_STR
    CALL _RT_PRINT_NL
    ; [22] goto L24
    JMP L24
L23:
    ; [23] imprimir "no es mayor que 5"
    LEA SI, str_2
    CALL _RT_PRINT_STR
    CALL _RT_PRINT_NL
L24:
    ; [24] [24] = x < 5
    MOV AX, var_x
    MOV BX, 5
    CMP AX, BX
    MOV AX, 1
    JL _CMP_T_24
    XOR AX, AX
_CMP_T_24:
    MOV tmp_24, AX
    ; [25] ifFalse [24] goto L27
    MOV AX, tmp_24
    CMP AX, 0
    JNE _NO_JMPF_25
    JMP L27
_NO_JMPF_25:
    ; [26] imprimir "Es mayor que 5"
    LEA SI, str_1
    CALL _RT_PRINT_STR
    CALL _RT_PRINT_NL
L27:
    ; Fin del programa (DOS INT 21h / AH=4Ch)
    MOV AX, 4C00h
    INT 21h
MAIN ENDP

; =========================================================================
; Rutinas auxiliares de tiempo de ejecución (8086 puro + DOS INT 21h)
; =========================================================================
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
_RT_PRINT_NL ENDP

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
_RT_PRINT_STR ENDP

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
_RT_PRINT_INT ENDP

_RT_COPY_STR PROC
    PUSH AX
    PUSH CX
    PUSH SI
    PUSH DI
    MOV CX, 127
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
_RT_COPY_STR ENDP

_RT_READ_STR PROC
    PUSH AX
    PUSH CX
    PUSH DX
    PUSH SI
    PUSH DI
    MOV BYTE PTR _rt_inbuf, 127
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
_RT_READ_STR ENDP

_RT_READ_INT PROC
    PUSH BX
    PUSH CX
    PUSH DX
    PUSH SI
    MOV BYTE PTR _rt_inbuf, 127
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
_RT_READ_INT ENDP

_RT_ERR_DIV0 PROC
    LEA SI, _rt_msg_div0
    CALL _RT_PRINT_STR
    CALL _RT_PRINT_NL
    MOV AX, 4C01h
    INT 21h
_RT_ERR_DIV0 ENDP

END MAIN
