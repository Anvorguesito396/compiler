; Promedio de cuatro calificaciones - MASM 6.11 / 8086
.MODEL SMALL
.STACK 100h
INCLUDE MACROS.INC
.DATA
    titulo DB 'PROMEDIO DE CALIFICACIONES',0
    aviso DB 'Ingresa cuatro calificaciones enteras de 0 a 100',0
    p1 DB 'Calificacion 1:',0
    p2 DB 'Calificacion 2:',0
    p3 DB 'Calificacion 3:',0
    p4 DB 'Calificacion 4:',0
    promedio DB 'Promedio:',0
    aprobado DB 'ACREDITADO',0
    reprobado DB 'REPROBADO',0
    pausa DB 'Presiona ENTER para salir',0
    suma DW 0
    fraccion DW 0
.CODE
MAIN PROC
    MOV AX,@DATA
    MOV DS,AX
    MOV ES,AX
    LIMPIAR_PANTALLA
    MARCO
    CENTRAR titulo,2
    CENTRAR aviso,4
    CENTRAR p1,7
    POSICIONAR 7,50
    CALL LEER_CAL
    ADD suma,AX
    CENTRAR p2,9
    POSICIONAR 9,50
    CALL LEER_CAL
    ADD suma,AX
    CENTRAR p3,11
    POSICIONAR 11,50
    CALL LEER_CAL
    ADD suma,AX
    CENTRAR p4,13
    POSICIONAR 13,50
    CALL LEER_CAL
    ADD suma,AX

    ; Promedio exacto: el resto de dividir entre 4 equivale a 00/25/50/75.
    MOV AX,suma
    XOR DX,DX
    MOV BX,4
    DIV BX
    MOV fraccion,DX
    CENTRAR promedio,16
    POSICIONAR 16,47
    CALL _RT_PRINT_INT
    MOV AL,'.'
    CALL LN_ECO
    MOV AX,fraccion
    MOV BX,25
    MUL BX
    CMP AX,0
    JNE MOSTRAR_DEC
    PUSH AX
    MOV AL,'0'
    CALL LN_ECO
    POP AX
MOSTRAR_DEC:
    CALL _RT_PRINT_INT
    ; Comparar suma >= 280 equivale a promedio >= 70 exacto.
    CMP suma,280
    JAE SI_ACREDITA
    JMP NO_ACREDITA
SI_ACREDITA:
    CENTRAR aprobado,19
    JMP FINALIZAR
NO_ACREDITA:
    CENTRAR reprobado,19
FINALIZAR:
    CENTRAR pausa,22
    ESPERAR_ENTER
    MOV AX,4C00h
    INT 21h
MAIN ENDP

; Lee solo digitos. Enter requiere al menos un digito.
; Rechaza valores superiores a 100 y permite retroceso.
LEER_CAL PROC NEAR
    PUSH BX
    PUSH CX
    PUSH DX
    PUSH SI
    XOR BX,BX
    XOR CX,CX
LC_TECLA:
    XOR AH,AH
    INT 16h
    CMP AL,0Dh
    JNE LC_NO_ENTER
    CMP CX,0
    JE LC_TECLA
    MOV AX,BX
    POP SI
    POP DX
    POP CX
    POP BX
    RET
LC_NO_ENTER:
    CMP AL,08h
    JE LC_BORRAR
    CMP AL,'0'
    JB LC_TECLA
    CMP AL,'9'
    JA LC_TECLA
    CMP CX,3
    JAE LC_TECLA
    SUB AL,'0'
    XOR AH,AH
    MOV SI,AX
    MOV AX,BX
    MOV DX,10
    MUL DX
    ADD AX,SI
    CMP AX,100
    JA LC_TECLA
    MOV BX,AX
    INC CX
    MOV AX,SI
    ADD AL,'0'
    CALL LN_ECO
    JMP LC_TECLA
LC_BORRAR:
    CMP CX,0
    JE LC_TECLA
    MOV AX,BX
    XOR DX,DX
    MOV SI,10
    DIV SI
    MOV BX,AX
    DEC CX
    MOV AL,08h
    CALL LN_ECO
    MOV AL,' '
    CALL LN_ECO
    MOV AL,08h
    CALL LN_ECO
    JMP LC_TECLA
LEER_CAL ENDP

LN_ECO PROC NEAR
    PUSH AX
    PUSH BX
    PUSH CX
    PUSH DX
    MOV AH,0Eh
    MOV BX,0007h
    INT 10h
    POP DX
    POP CX
    POP BX
    POP AX
    RET
LN_ECO ENDP
INCLUDE LIBRERIA.INC
END MAIN
