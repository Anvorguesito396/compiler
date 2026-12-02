# Generador de Código Objeto (Ensamblador 8086)

Consume los triplos optimizados en JSON (`optimizador/output/triplos_optimizados.json`) y genera código ensamblador 8086 puro (`.MODEL SMALL`, `.STACK 100h`, `.DATA`, `.CODE`), compatible con **MASM**, **TASM** y **EMU8086**.

## Versiones disponibles

- **Versión 1 (`GeneradorCodigoObjeto.py` / `compilar_objeto.bat`)**: genera un `.asm` autocontenido con las rutinas DOS `INT 21h` incluidas al final del archivo, en `Codigo_Objeto/output/`.
- **Versión 2 (`GeneradorCodigoObjeto_v2.py` / `compilar_objeto_v2.bat`)**: genera en `Codigo_Objeto/output_v2/codigo_objeto.asm` **únicamente el código objeto limpio traducido de los triplos** (`MAIN PROC` y `.DATA` del programa), manteniendo todas las rutinas auxiliares fuera del programa en `Codigo_Objeto/rutinas_8086.txt` (y dejando en `Codigo_Objeto/output_v2/rutinas_usadas.txt` las requeridas por el programa listas para copiar y pegar si se desea ensamblar en EMU8086/MASM).

## Ejecución

Desde la raíz del proyecto:

```powershell
# Versión 2 (código objeto limpio + rutinas aparte en .txt)
.\compilar_objeto_v2.bat
.\compilar_objeto_v2.bat --fuente progfte1.txt
python -X utf8 -B Codigo_Objeto/GeneradorCodigoObjeto_v2.py
python -X utf8 -B Codigo_Objeto/pruebas_codigo_objeto_v2.py

# Versión 1 (todo unido en el mismo .asm)
.\compilar_objeto.bat
python -X utf8 -B Codigo_Objeto/pruebas_codigo_objeto.py
```

## Archivos de la Versión 2

- `Codigo_Objeto/rutinas_8086.txt`: biblioteca maestra externa con las variables auxiliares `.DATA` y los 10 procedimientos runtime 8086.
- `Codigo_Objeto/output_v2/codigo_objeto.asm`: ensamblador limpio obtenido directamente de los triplos optimizados (sin rutinas embebidas).
- `Codigo_Objeto/output_v2/rutinas_usadas.txt`: extracto de `rutinas_8086.txt` con solo lo que llama `codigo_objeto.asm`, listo para copiar/pegar en `.DATA` y antes de `END MAIN`.
- `Codigo_Objeto/output_v2/codigo_objeto.txt`: listado numerado del `.asm`.
- `Codigo_Objeto/output_v2/costos_codigo_objeto.txt`: reporte detallado del costo total y subcostos bajo el modelo del Libro del Dragón y el modelo arquitectónico Intel 8086 (bytes y ciclos).
- `Codigo_Objeto/output_v2/codigo_objeto.json`: reporte estructurado de la traducción y costos.
