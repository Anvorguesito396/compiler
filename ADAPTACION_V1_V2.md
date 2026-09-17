# Adaptación de los analizadores originales

Las V1 se conservan sin cambios. Las V2 recuperan la organización y los comentarios aplicables de los originales y mantienen la interfaz usada por el semántico V3.

## Léxico

- Se conservan `reservadas`, `tokens_def`, `grupos`, `obtenerDefault`, los códigos de lexemas y el recorrido por líneas de `analizadorLexico`.
- `analizadorLexico` ahora devuelve `(tokens, errores)`. Sus tokens conservan seis campos: tipo, lexema, valor, línea, columna y código. El valor numérico se conserva como texto para no imponer el límite de conversión de enteros de Python.
- `eliminarComentarios` distingue cadenas y comentarios. Sustituye comentarios por espacios y conserva los saltos de línea; informa comentarios sin cierre cuando se le pasa la lista de errores.
- `generarDepurado` es auxiliar y preserva separadores y contenido de cadenas. No alimenta al parser ni elimina todos los espacios.
- `generarTablaSimbolos` conserva la tabla informativa original. No determina los tipos semánticos ni ejecuta asignaciones.
- `analizar_lexico` adapta las tuplas a `Token(tipo, lexema, linea, columna)` y añade EOF. Los errores no borran tokens anteriores.
- `analizarArchivoFuente` coordina la lectura y el informe JSON. La ejecución integrada sigue pasando objetos en memoria; no se recupera el formato ambiguo de `.tab` separado por espacios.

## Sintáctico

- Se recuperan `token_actual`, `tipo_actual`, `linea_actual`, `sincronizar`, `r_declaraciones`, `r_asignacion`, `r_leer`, `r_imprimir` y `r_si`.
- `r_expresion` y `r_termino` conservan sus recorridos separados y la precedencia original.
- Se recuperan comentarios, mensajes y las funciones originales `aplanar` e `imprimir_arbol`.
- Las posiciones se toman del token actual y se guardan en el AST, incluidos operadores e inicializadores.
- No se eliminan comas consecutivas. La recuperación registra el error antes de continuar.
- `ErrorSintactico` interrumpe la regla incompleta y permite sincronizar en declaraciones o sentencias. `parsear` devuelve `None` si hay errores; un árbol parcial no pasa a semántica.
- Las comprobaciones de variables no declaradas pertenecen al semántico.

## Integración y comprobaciones

El semántico V3 mantiene sus imports y sus mensajes: no fue necesario modificarlo. Un error léxico bloquea sintaxis y semántica; un error sintáctico bloquea semántica. Las salidas de V3 se sobrescriben incluso al fallar, evitando reutilizar un AST anterior.

Comandos desde la raíz del proyecto:

```powershell
python -B Semantico/SemV3/AnalizadorSemanticoV3.py --fuente progfte1.txt
python -B Semantico/SemV3/pruebas_semantico_v3.py
python -B Semantico/SemV2/pruebas_semantico_v2.py
python -B pruebas_adaptacion_v1_v2.py
```

Resultados verificados: 142/142, 93/93 y 33/33, respectivamente. Las suites tienen cobertura superpuesta; no representan casos únicos acumulables. El informe adicional se guarda en `Semantico/SemV3/output/resultados_adaptacion_v1_v2.json` y contiene el resultado esperado y observado de cada prueba.

Los programas de ejemplo conservan 0 errores (`progfte1.txt`), 30 semánticos (`progfte2.txt`), 8 sintácticos (`progfte2_sintactico.txt`) y 6 léxicos (`progfte2_lexico.txt`). Estos resultados verifican los casos ensayados; no garantizan ausencia de cualquier error posible.
