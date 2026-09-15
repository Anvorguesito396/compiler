# Analizador semántico V2 compatible con las fases originales

Esta es la versión que corresponde al alcance solicitado. El archivo
`AnalizadorSemanticoV2.py` es autónomo y **no importa ni utiliza `V2/compilador.py`**.
No modifica los tres analizadores originales ni introduce una gramática nueva.

## Ejecutar

Desde la raíz del repositorio:

```powershell
python -B Semantico/AnalizadorSemanticoV2.py --fuente progfte.txt
python -B Semantico/pruebas_semantico_v2.py
```

El primer comando ejecuta el sintáctico original, que invoca el léxico original,
en una carpeta temporal con una copia del fuente. No hay archivos antiguos en
esa carpeta. El semántico solo recibe el AST recién generado si las fases
anteriores tienen éxito. Los mensajes léxicos se detectan mediante el texto
`[Error lexico]` que actualmente emite el léxico; este contrato deberá revisarse
si se cambia su formato. Los originales no ofrecen un resultado estructurado de
errores léxicos.

También puede analizarse un AST existente:

```powershell
python -B Semantico/AnalizadorSemanticoV2.py --ast progfte.ast.json
```

En este modo no es posible certificar que el JSON corresponda al fuente actual.
Para evitar ese riesgo se recomienda `--fuente`.

Las salidas van a `Semantico/salida_v2` o a `--salida DIRECTORIO`:

- `progfte.sem.v2`: árbol anotado o errores.
- `progfte.sem.v2.json`: AST anotado, tabla, diagnósticos, log de las fases
  originales y traza de la pila. Si falla una fase previa, el AST es `null`.

Ambas salidas se reemplazan por el estado de la ejecución actual. El programa
devuelve 0 en caso de éxito y 1 ante un fallo de entrada, fases previas o semántica.

## Correcciones exclusivamente semánticas

- Reconocer `si`, `condicion`, `entonces`, `sino` del AST real.
- Analizar ambas ramas y anidamientos, aun si la condición tiene errores.
- Comprobar cada operador y propagar el tipo `error`.
- Comprobar los inicializadores que el sintáctico guarda en `valor` como lexemas.
- Mantener una tabla global y registrar primero todas las declaraciones, como
  en el semántico original. No se añaden reglas de inicialización definida,
  ámbitos locales, autorreferencias o referencias futuras.
- Usar una pila semántica explícita para reducir los tipos de los operandos.
- Anotar expresiones y destinos y mostrar la jerarquía completa.
- Detectar nodos incompletos/desconocidos sin anunciar un éxito falso.
- Limpiar el estado cuando se reutiliza el analizador.

Reglas de tipos: aritmética y orden requieren enteros; igualdad requiere tipos
iguales; las asignaciones requieren igualdad exacta de tipos. La igualdad entre
cadenas o booleanos es una decisión pendiente de contraste con la práctica 1.
`imprimir` acepta los tres tipos. No se calculan valores ni se añade división por
cero, ciclos, funciones, operadores unarios o impresiones especializadas.

## Limitaciones de las fases originales, sin corregirlas

1. **Ubicaciones:** el AST no transporta columnas, las hojas suelen tener línea
   `-1` y las declaraciones adicionales separadas por coma también. Se hereda
   la línea de la sentencia cuando existe; columna desconocida se guarda como
   `null`. Para precisión real habría que conservar ubicaciones en el sintáctico.
2. **Reconstrucción de líneas:** `_lineas_reales_fuente` vuelve a tokenizar el
   texto con otra expresión regular y elimina comentarios por línea; comentarios
   multilínea pueden desalinear las posiciones. Conviene pasar la ubicación de
   cada token original, pero no se ha modificado ese mecanismo.
3. **Errores de variables dentro del sintáctico:** el parser ya diagnostica usos
   no declarados en varios contextos y deja de producir el AST. En esos casos
   el semántico no llega a ejecutarse; se muestra el log original. Cambiar la
   responsabilidad de esos diagnósticos requiere una decisión sobre el parser.
4. **Errores previos y archivos viejos:** el sintáctico puede finalizar con código
   0 aunque haya errores y dejar un AST anterior en su carpeta de trabajo. El
   modo `--fuente` evita reutilizarlo mediante una carpeta nueva por ejecución.
5. **Contrato léxico:** los errores se imprimen y algunos tokens se descartan;
   no se devuelve una lista estructurada de errores. El envoltorio bloquea la
   fase semántica si encuentra el marcador léxico conocido.

Las restricciones del parser (inicializadores simples y condiciones con operador
relacional) se respetan: no se sustituyen ni amplían sus producciones.

## Pruebas y evaluación

`resultados_semantico_v2.json` registra 93 pruebas aprobadas de 93:

- 18 programas ejecutados por las fases originales y el nuevo semántico.
- 2 bloqueos ante errores de las fases originales.
- 63 combinaciones de operadores y tipos sobre el formato del AST original.
- 6 casos de AST inválido.
- 4 verificaciones de ubicación, árbol, estado y hashes de archivos originales.

Los hashes comprueban que la suite no altera los tres scripts originales.
No se presenta la calificación de la implementación alternativa `V2/` como
calificación de esta versión. Sigue pendiente el criterio completo de línea y
columna, además de la documentación formal, exposición y entrega. Las pruebas
confirman el comportamiento cubierto, no ausencia de todos los posibles errores.
