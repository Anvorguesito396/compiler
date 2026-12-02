 ; Biblioteca de rutinas 8086 - MASM 6.11
; Incluir despues de MAIN ENDP y antes de END MAIN.
.DATA
    _rt_str_true  DB 'verdadero', 0
    _rt_str_false DB 'falso', 0
    _rt_msg_div0  DB 'Error en tiempo de ejecucion: division entre cero', 0
    _rt_inbuf     DB 127, 0, 128 DUP(0)
    _rt_boolbuf   DB 128 DUP(0)

.CODE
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
_RT_PRINT_BOOL ENDP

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
_RT_CMP_STR ENDP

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
_RT_READ_BOOL ENDP

_RT_ERR_DIV0 PROC
    LEA SI, _rt_msg_div0
    CALL _RT_PRINT_STR
    CALL _RT_PRINT_NL
    MOV AX, 4C01h
    INT 21h
_RT_ERR_DIV0 ENDP
