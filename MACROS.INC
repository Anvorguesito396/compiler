; MACROS.INC - MASM 6.11 / 8086 / DOSBox
; INCLUDE antes de MAIN PROC. Pantalla modo texto 80x25, pagina 0.
; Coordenadas base cero. Cadenas ASCIIZ (terminadas en 0).

POSICIONAR MACRO fila, columna
    PUSH AX
    PUSH BX
    PUSH DX
    MOV DH, fila
    MOV DL, columna
    MOV AH, 02h
    XOR BH, BH
    INT 10h
    POP DX
    POP BX
    POP AX
ENDM

LIMPIAR_PANTALLA MACRO
    PUSH AX
    PUSH BX
    PUSH CX
    PUSH DX
    MOV AX, 0003h
    INT 10h
    POP DX
    POP CX
    POP BX
    POP AX
ENDM

CENTRAR MACRO texto, fila
    LOCAL contar, calculo, mostrar, fin
    PUSH AX
    PUSH BX
    PUSH CX
    PUSH DX
    PUSH SI
    LEA SI, texto
    XOR CX, CX
contar:
    CMP CX, 78
    JAE calculo
    CMP BYTE PTR [SI], 0
    JE calculo
    INC SI
    INC CX
    JMP contar
calculo:
    MOV AX, 80
    SUB AX, CX
    SHR AX, 1
    MOV DH, fila
    MOV DL, AL
    MOV AH, 02h
    XOR BH, BH
    INT 10h
    LEA SI, texto
    JCXZ fin
mostrar:
    ; BIOS teletipo imprime y avanza el cursor.
    MOV AL, [SI]
    MOV AH, 0Eh
    XOR BH, BH
    MOV BL, 07h
    INT 10h
    INC SI
    LOOP mostrar
fin:
    POP SI
    POP DX
    POP CX
    POP BX
    POP AX
ENDM

MARCO MACRO
    LOCAL lados
    PUSH AX
    PUSH BX
    PUSH CX
    PUSH DX
    POSICIONAR 0, 0
    MOV AX, 092Ah
    MOV BX, 0007h
    MOV CX, 80
    INT 10h
    POSICIONAR 24, 0
    MOV AX, 092Ah
    MOV BX, 0007h
    MOV CX, 80
    INT 10h
    MOV DH, 1
lados:
    XOR DL, DL
    MOV AH, 02h
    XOR BH, BH
    INT 10h
    MOV AX, 092Ah
    MOV BX, 0007h
    MOV CX, 1
    INT 10h
    MOV DL, 79
    MOV AH, 02h
    INT 10h
    MOV AX, 092Ah
    INT 10h
    INC DH
    CMP DH, 24
    JB lados
    POSICIONAR 2, 2
    POP DX
    POP CX
    POP BX
    POP AX
ENDM

ESPERAR_ENTER MACRO
    LOCAL esperar
    PUSH AX
esperar:
    XOR AH, AH
    INT 16h
    CMP AL, 0Dh
    JNE esperar
    POP AX
ENDM
