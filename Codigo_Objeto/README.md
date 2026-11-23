# Generador de Código Objeto (Ensamblador 8086)

Primera versión del generador de código objeto del compilador. Consume los triplos optimizados en JSON (`optimizador/output/triplos_optimizados.json`) y genera código ensamblador 8086 puro (`.MODEL SMALL`, `.STACK 100h`, `.DATA`, `.CODE`), compatible con **MASM**, **TASM** y **EMU8086** mediante interrupciones DOS `INT 21h`.

## Ejecución

Desde la raíz del proyecto:

```powershell
# 1) Ejecutar solo el generador usando optimizador/output/triplos_optimizados.json
python -B Codigo_Objeto/GeneradorCodigoObjeto.py

# 2) Ejecutar la cadena completa (Léxico -> Sintáctico -> Semántico -> 3D V2 -> Optimizador -> Código Objeto)
.\compilar_objeto.bat
.\compilar_objeto.bat --fuente progfte1.txt

# 3) Ejecutar las pruebas automáticas (validador de sintaxis 8086 + emulador 8086/DOS)
python -B Codigo_Objeto/pruebas_codigo_objeto.py
```

## Archivos generados

En `Codigo_Objeto/output`:

- `codigo_objeto.asm`: código ensamblador 8086 listo para ensamblar en EMU8086, MASM o TASM.
- `codigo_objeto.txt`: listado numerado del ensamblador generado.
- `codigo_objeto.json`: reporte estructurado con arquitectura, tabla de datos (`.DATA`), etiquetas, rutinas runtime incluidas, advertencias y líneas generadas.

Si alguna fase previa o la generación falla, los archivos de salida se invalidan automáticamente con `exito: false`.

## Decisiones técnicas (8086 puro)

- **Sin colisiones de nombres**: todas las variables llevan prefijo `var_` (con desambiguación insensible a mayúsculas), los temporales `tmp_<i>`, las literales de cadena `str_<k>` y las etiquetas de salto `L<i>`. Esto evita conflictos con registros (`AX`, `BX`, `SI`, ...) e instrucciones (`ADD`, `DIV`, `MOV`, `END`, ...).
- **Tipos de datos**:
  - `ent`: entero con signo de 16 bits (`DW 0`, rango `-32768..32767`). División con `CWD` + `IDIV BX` y verificación de división entre cero (`_RT_ERR_DIV0`).
  - `bool`: palabra de 16 bits (`DW 0`, `0 = falso`, `1 = verdadero`).
  - `cad`: búfer ASCIIZ terminado en `0` (`DB 128 DUP(0)`), con copia por valor (`_RT_COPY_STR`) y comparación carácter por carácter (`_RT_CMP_STR`) para soportar `==` entre cadenas y literales con `$` o comillas simples.
- **Saltos seguros en 8086**: `JMPF` y la verificación de división entre cero usan saltos cortos sobre un `JMP`/`CALL` cercano, evitando el error `Jump out of range` (±127 bytes) en bloques `si`/`sino` grandes.
- **Solo instrucciones 8086 puras**: sin instrucciones 186/286/386 (`PUSHA`, `SETG`, `IMUL reg, imm`, etc.). Solo se incluyen en `.CODE` las rutinas runtime realmente utilizadas por el programa.
- **Inferencia de tipos**: deduce los tipos directamente desde `triplos_optimizados.json` cuando se ejecuta de forma independiente, y acepta opcionalmente `--simbolos codigo3D/output_v2/analisis.json` (usado por `compilar_objeto.bat`) para garantizar tipos exactos en variables que solo aparecen en `LEER`/`IMPRIMIR`.
