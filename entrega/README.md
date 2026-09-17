# Analizadores para entrega

Los tres archivos se comunican entre sí dentro de esta carpeta y no importan las versiones de Lexico, Sintactico o Semantico. El analizador semántico incluye su clase base en el mismo archivo.

## Ejecutar desde la raíz del proyecto

```powershell
python -B entrega/AnalizadorSemantico.py --fuente progfte1.txt
python -B entrega/AnalizadorLexico.py progfte1.txt
python -B entrega/AnalizadorSintactico.py progfte1.txt
```

El semántico ejecuta las tres fases. No es necesario ejecutar los otros dos primero.

Las rutas relativas de entrada se resuelven respecto a la carpeta padre de entrega (la raíz del proyecto), incluso al ejecutar desde otro directorio. También se admiten rutas absolutas. Sin indicar entrada, los tres usan el archivo global `progfte2.txt`, que contiene errores intencionales.

## Salidas

Por defecto todas se guardan en `entrega/output`:

- `progfte.lex.json`: ejecución independiente del léxico.
- `progfte.sin.json`: ejecución independiente del sintáctico.
- `progfte.sem.json`: resultado de la cadena completa.
- `progfte.sem`: árbol anotado o diagnósticos legibles.
- `progfte.ast.json`, `progfte.tok.json`, `progfte.tab.json`: árbol, tokens y tabla de la cadena completa.
- `comprobaciones_entrega.json`: resultado de las 77 comprobaciones de preparación.

Las salidas de cada comando se reemplazan al volver a ejecutarlo. La opción `--salida` permite elegir otra carpeta explícitamente. Las salidas de ejemplo incluidas corresponden a `progfte1.txt`.
