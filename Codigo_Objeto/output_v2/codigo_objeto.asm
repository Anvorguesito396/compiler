; =========================================================================
; Código objeto 8086 (V2) - Traducción directa de triplos optimizados
; Rutinas externas en: Codigo_Objeto/rutinas_8086.txt (y rutinas_usadas.txt)
; =========================================================================

.MODEL SMALL
.STACK 100h

.DATA
    ; Variables del programa
    var_x DW 0
    ; Temporales de triplos
    tmp_1 DW 0
    ; Literales de cadena (ASCIIZ)
    str_0 DB 'Es mayor que 5', 0
    str_1 DB 'no es mayor que 5', 0
    ; [Pegar aquí las variables auxiliares .DATA de rutinas_usadas.txt]

.CODE
MAIN PROC
    MOV AX, @DATA
    MOV DS, AX
    MOV ES, AX

    ; [0] leer x
    CALL _RT_READ_INT
    MOV var_x, AX
    ; [1] [1] = x > 5
    MOV AX, var_x
    MOV BX, 5
    CMP AX, BX
    MOV AX, 1
    JG _CMP_T_1
    XOR AX, AX
_CMP_T_1:
    MOV tmp_1, AX
    ; [2] ifFalse [1] goto L5
    MOV AX, tmp_1
    CMP AX, 0
    JNE _NO_JMPF_2
    JMP L5
_NO_JMPF_2:
    ; [3] imprimir "Es mayor que 5"
    LEA SI, str_0
    CALL _RT_PRINT_STR
    CALL _RT_PRINT_NL
    ; [4] goto L6
    JMP L6
L5:
    ; [5] imprimir "no es mayor que 5"
    LEA SI, str_1
    CALL _RT_PRINT_STR
    CALL _RT_PRINT_NL
L6:
    ; Fin del programa (DOS INT 21h / AH=4Ch)
    MOV AX, 4C00h
    INT 21h
MAIN ENDP
INCLUDE libreria.inc

; [Pegar aquí los procedimientos de rutinas_usadas.txt: _RT_PRINT_NL, _RT_PRINT_STR, _RT_READ_INT]

END MAIN
