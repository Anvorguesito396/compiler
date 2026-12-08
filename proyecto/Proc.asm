.MODEL SMALL              ; Modelo pequeño
.STACK 100h               ; Segmento de pila 256 posiciones

CR EQU 13                 ; Retorno de carro
LF EQU 10                 ; Nueva línea

.DATA                     ; Segmento de datos
TEXTO1 DB 'Multiplicaci',163,'n de dos cifras $',CR,LF
TEXTO2 DB CR,LF,'Proporcione el primer n',162,'mero (dos cifras) x= $',CR,LF
TEXTO3 DB CR,LF,'Proporcione el segundo (dos cifras) y= $',CR,LF
TEXTO4 DB CR,LF,'Los resultados x/y x+y y xy son: $',CR,LF

.CODE                     ; Código del programa
main PROC

    ; Inicializar segmento de datos
    MOV AX, @DATA
    MOV DS, AX

    ; Texto de presentación
    LEA DX, TEXTO1        ; Carga el texto
    MOV AH, 9h            ; Imprimir en pantalla
    INT 21h               ; Llama al sistema operativo

    ; *** AQUI SE INICIA EL PROGRAMA ***

    ; 1) Pedir primer valor
    LEA DX, TEXTO2        ; Carga el texto
    MOV AH, 9h            ; Imprimir en pantalla
    INT 21h               ; Llama al sistema operativo

    call dosv             ; Recibe el primer valor
    MOV BH, BL            ; Se guarda en BH

    ; 2) Pedir segundo valor
    LEA DX, TEXTO3        ; Carga el texto
    MOV AH, 9h            ; Imprimir en pantalla
    INT 21h               ; Llama al sistema operativo

    call dosv             ; Recibe el segundo valor
                          ; El resultado queda en BL

    ; 3) Operaciones

    ; 3.1) Multiplicación
    MOV AL, BH
    MOV CL, BL
    MUL CL                ; AX = BH * BL
    PUSH AX               ; Guardar resultado en pila

    ; 3.2) Suma
    MOV AX, 0000H
    MOV AL, BH
    ADD AL, BL            ; AL = BH + BL
    PUSH AX               ; Guardar resultado en pila

    ; 3.3) División
    MOV AL, BH
    MOV AH, 00H
    MOV CL, BL
    DIV CL                ; AL = BH / BL

    ; 4) Mostrar resultados

    ; 4.1) Letrero
    MOV BX, AX            ; Guardar resultado de la división
    LEA DX, TEXTO4        ; Carga el texto
    MOV AH, 9h            ; Imprimir en pantalla
    INT 21h               ; Llama al sistema operativo
    MOV AX, BX            ; Volver a colocar resultado en AX

    ; 4.2) Resultado entero de la división
    call MosCu

    ; 4.3) Resultado de la suma
    POP AX
    call MosCu

    ; 4.4) Resultado de la multiplicación
    POP AX
    call MosCu

    ; *** AQUI SE FINALIZA EL PROGRAMA ***

    MOV AX, 4C00h         ; Función 4Ch = terminar programa
    INT 21h

main ENDP

; ================================================
; PROCEDIMIENTOS
; ================================================

; Imprime un espacio en pantalla
espacio PROC
    MOV DL, 20H           ; Código ASCII del espacio
    MOV AH, 06H           ; Imprimir carácter en DL
    INT 21H
    RET
espacio ENDP

; Imprime 2 caracteres: BH y BL
dosc PROC
    MOV DL, BH
    MOV AH, 06H           ; Imprimir ASCII de BH
    INT 21H
    MOV DL, BL
    MOV AH, 06H           ; Imprimir ASCII de BL
    INT 21H
    RET
dosc ENDP

; Recibe dos cifras del teclado y las guarda en BL
dosv PROC
    ; a) Primer carácter (decenas)
    MOV AH, 01            ; Leer del teclado 1 carácter
    INT 21H
    SUB AL, 30H           ; Convertir ASCII a decimal
    MOV CL, 0AH
    MUL CL                ; Multiplicar por 10 (decenas)
    MOV BL, AL            ; Guardar en BL

    ; b) Segundo carácter (unidades)
    MOV AH, 01            ; Leer del teclado 1 carácter
    INT 21H
    SUB AL, 30H           ; Convertir ASCII a decimal
    ADD BL, AL            ; Sumar unidades a decenas
    RET
dosv ENDP

; Ajuste de miles y centenas (de AX a BX)
AjuMyC PROC
    MOV DX, 0000H
    MOV CX, 100
    DIV CX                ; AX / 100 = centenas en AX, resto en DX
    AAM                   ; Ajuste ASCII de centenas
    ADD AX, 3030H         ; Convertir a ASCII
    MOV BX, AX
    MOV CX, DX
    RET
AjuMyC ENDP

; Ajuste de decenas y unidades (de CX a AX)
AjuDyU PROC
    XCHG AX, CX           ; Intercambiar registros
    AAM                   ; Ajuste ASCII de decenas y unidades
    ADD AX, 3030H         ; Convertir a ASCII
    RET
AjuDyU ENDP

; Mostrar 4 cifras a partir de un valor en AX
MosCu PROC
    call AjuMyC           ; Ajustar miles y centenas
    call dosc             ; Imprimir centenas
    call AjuDyU           ; Ajustar decenas y unidades
    MOV BX, AX
    call dosc             ; Imprimir decenas y unidades
    call espacio          ; Imprimir espacio separador
    RET
MosCu ENDP

END main                  ; Fin del programa