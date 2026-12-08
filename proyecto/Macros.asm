INCLUDE libreria.inc       ; Incluir archivo de macros

.MODEL SMALL               ; Modelo de memoria pequeño
.STACK 100h                ; Segmento de pila de 256 posiciones

.DATA                      ; Segmento de datos
TEXTO1 DB 'Programas en ENSAMBLADOR $'  ; Cadena 1 (termina en $ para INT 21h/9h)
TEXTO2 DB 'UTEL 2014 $'                 ; Cadena 2
TEXTO3 DB 'Menu:$'                      ; Cadena 3

.CODE                      ; Inicio del segmento de código
main PROC
    ; Inicializar segmentos de datos
    MOV AX, @DATA
    MOV DS, AX             ; Apuntar DS al segmento de datos
    MOV ES, AX             ; ES también (necesario para INT 10h)

    ; Limpiar pantalla
    cls

    ; Dibujar marcos
    marco 0,79,0,24        ; Marco grande (toda la pantalla)
    marco 1,38,6,22        ; Marco mediano lado izquierdo
    marco 39,78,6,22       ; Marco mediano lado derecho

    ; Mostrar textos en pantalla
    gotoxy 14,2            ; Columna 14, fila 2
    muestra TEXTO1         ; Mostrar "Programas en ENSAMBLADOR"

    gotoxy 26,3            ; Columna 26, fila 3
    muestra TEXTO2         ; Mostrar "UTEL 2014"

    gotoxy 35,5            ; Columna 35, fila 5
    muestra TEXTO3         ; Mostrar "Menu:"

    ; Esperar tecla del usuario
    getche

    ; Limpiar pantalla al terminar
    cls

    ; Terminar programa
    MOV AX, 4C00h          ; Función 4Ch = terminar, código de salida 0
    INT 21h                ; Llamada al sistema operativo
main ENDP

END main                   ; Fin del programa, punto de entrada: main
