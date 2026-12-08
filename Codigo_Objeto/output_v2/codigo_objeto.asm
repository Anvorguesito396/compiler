; =========================================================================
; Código objeto 8086 (V2) - Traducción directa de triplos optimizados
; Rutinas externas en: Codigo_Objeto/rutinas_8086.txt (y rutinas_usadas.txt)
; =========================================================================
INCLUDE macros.inc

.MODEL SMALL
.STACK 100h

.DATA
    ; Variables del programa
    var_cal1 DW 0
    var_cal2 DW 0
    var_cal3 DW 0
    var_cal4 DW 0
    var_x DW 0
    ; Temporales de triplos
    tmp_8 DW 0
    tmp_9 DW 0
    tmp_10 DW 0
    tmp_12 DW 0
    tmp_14 DW 0
    ; Literales de cadena (ASCIIZ)
    str_0 DB 'Ingrese la calificicacion 1: ', 0
    str_1 DB 'Ingrese la calificicacion 2: ', 0
    str_2 DB 'Ingrese la calificicacion 3: ', 0
    str_3 DB 'Ingrese la calificicacion 4: ', 0
    str_4 DB 'Aprobado', 0
    str_5 DB 'Reprobado', 0
    ; Textos de interfaz grafica (MACROS.INC)
    _ui_titulo DB 'EJECUCION DEL PROGRAMA', 0
    _ui_salir DB 'Presione ENTER para salir...', 0
    ; [Pegar aquí las variables auxiliares .DATA de rutinas_usadas.txt]

.CODE
MAIN PROC
    MOV AX, @DATA
    MOV DS, AX
    MOV ES, AX

    ; Interfaz grafica en modo texto (MACROS.INC)
    LIMPIAR_PANTALLA
    MARCO
    CENTRAR _ui_titulo, 1
    POSICIONAR 3, 2

    ; [0] imprimir "Ingrese la calificicacion 1: "
    LEA SI, str_0
    CALL _RT_PRINT_STR
    CALL _RT_PRINT_NL
    MOV AH, 03h
    XOR BH, BH
    INT 10h
    POSICIONAR DH, 2
    ; [1] leer cal1
    CALL _RT_READ_INT
    MOV var_cal1, AX
    MOV AH, 03h
    XOR BH, BH
    INT 10h
    POSICIONAR DH, 2
    ; [2] imprimir "Ingrese la calificicacion 2: "
    LEA SI, str_1
    CALL _RT_PRINT_STR
    CALL _RT_PRINT_NL
    MOV AH, 03h
    XOR BH, BH
    INT 10h
    POSICIONAR DH, 2
    ; [3] leer cal2
    CALL _RT_READ_INT
    MOV var_cal2, AX
    MOV AH, 03h
    XOR BH, BH
    INT 10h
    POSICIONAR DH, 2
    ; [4] imprimir "Ingrese la calificicacion 3: "
    LEA SI, str_2
    CALL _RT_PRINT_STR
    CALL _RT_PRINT_NL
    MOV AH, 03h
    XOR BH, BH
    INT 10h
    POSICIONAR DH, 2
    ; [5] leer cal3
    CALL _RT_READ_INT
    MOV var_cal3, AX
    MOV AH, 03h
    XOR BH, BH
    INT 10h
    POSICIONAR DH, 2
    ; [6] imprimir "Ingrese la calificicacion 4: "
    LEA SI, str_3
    CALL _RT_PRINT_STR
    CALL _RT_PRINT_NL
    MOV AH, 03h
    XOR BH, BH
    INT 10h
    POSICIONAR DH, 2
    ; [7] leer cal4
    CALL _RT_READ_INT
    MOV var_cal4, AX
    MOV AH, 03h
    XOR BH, BH
    INT 10h
    POSICIONAR DH, 2
    ; [8] [8] = cal1 + cal2
    MOV AX, var_cal1
    ADD AX, var_cal2
    MOV tmp_8, AX
    ; [9] [9] = [8] + cal3
    MOV AX, tmp_8
    ADD AX, var_cal3
    MOV tmp_9, AX
    ; [10] [10] = [9] + cal4
    MOV AX, tmp_9
    ADD AX, var_cal4
    MOV tmp_10, AX
    ; [11] x = [10]
    MOV AX, tmp_10
    MOV var_x, AX
    ; [12] [12] = x / 4
    MOV AX, var_x
    CWD
    MOV BX, 4
    IDIV BX
    MOV tmp_12, AX
    ; [13] x = [12]
    MOV AX, tmp_12
    MOV var_x, AX
    ; [14] [14] = x > 70
    MOV AX, var_x
    MOV BX, 70
    CMP AX, BX
    MOV AX, 1
    JG _CMP_T_14
    XOR AX, AX
_CMP_T_14:
    MOV tmp_14, AX
    ; [15] ifFalse [14] goto L18
    MOV AX, tmp_14
    CMP AX, 0
    JNE _NO_JMPF_15
    JMP L18
_NO_JMPF_15:
    ; [16] imprimir "Aprobado"
    LEA SI, str_4
    CALL _RT_PRINT_STR
    CALL _RT_PRINT_NL
    MOV AH, 03h
    XOR BH, BH
    INT 10h
    POSICIONAR DH, 2
    ; [17] goto L19
    JMP L19
L18:
    ; [18] imprimir "Reprobado"
    LEA SI, str_5
    CALL _RT_PRINT_STR
    CALL _RT_PRINT_NL
    MOV AH, 03h
    XOR BH, BH
    INT 10h
    POSICIONAR DH, 2
L19:
    CENTRAR _ui_salir, 23
    ESPERAR_ENTER
    LIMPIAR_PANTALLA
    ; Fin del programa (DOS INT 21h / AH=4Ch)
    MOV AX, 4C00h
    INT 21h
MAIN ENDP
INCLUDE libreria.inc

; [Pegar aquí los procedimientos de rutinas_usadas.txt: _RT_PRINT_NL, _RT_PRINT_STR, _RT_READ_INT]

END MAIN
