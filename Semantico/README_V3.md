# Léxico V2 + Sintáctico V2 + Semántico V3

## Archivos y enlace

```text
progfte.txt
    ↓ Lexico/AnalizadorLexicoV2.py
tokens con tipo, lexema, línea y columna + errores estructurados
    ↓ Sintactico/AnalizadorSintacticoV2.py
AST de la gramática original con ubicaciones + errores estructurados
    ↓ Semantico/AnalizadorSemanticoV3.py
tabla semántica + AST anotado + diagnósticos + traza de pila
```

Los analizadores originales y el semántico V2 permanecen intactos. El semántico
V3 hereda sus comprobaciones del archivo `Semantico/AnalizadorSemanticoV2.py` y
especializa las ubicaciones de operandos, operadores, lecturas e inicializadores.
No utiliza el compilador alternativo de la carpeta `V2` ni subprocesos para
comunicar las fases. Python 3.10+; no requiere paquetes externos.

## Ejecutar desde la raíz del repositorio

```powershell
python -B Semantico/AnalizadorSemanticoV3.py --fuente progfte.txt
python -B Semantico/AnalizadorSemanticoV3.py --fuente Semantico/ejemplos_v3/valido.txt
python -B Semantico/AnalizadorSemanticoV3.py --fuente Semantico/ejemplos_v3/errores_semanticos.txt
python -B Semantico/pruebas_semantico_v3.py
```

Las rutas absolutas permiten ejecutar desde cualquier otra carpeta. El fuente
predeterminado, si se omite `--fuente`, es `progfte.txt` en la raíz del repositorio.
`--salida DIRECTORIO` cambia la carpeta de resultados. La predeterminada es
`Semantico/salida_v3`.

Para ejecutar fases individuales:

```powershell
python -B Lexico/AnalizadorLexicoV2.py Semantico/ejemplos_v3/valido.txt
python -B Sintactico/AnalizadorSintacticoV2.py Semantico/ejemplos_v3/valido.txt
```

El sintáctico individual invoca primero el léxico V2. Las tres interfaces CLI
devuelven **0 si tienen éxito y 1 si encuentran errores** del fuente o de entrada.
Los argumentos CLI incorrectos producen el código 2 de argparse.

## Correcciones

### Léxico V2

- Recorre el texto original sin borrar comentarios antes de contar posiciones.
- Distingue comentarios reales de `/* ... */` dentro de una cadena.
- Conserva cada ocurrencia de un token; no reconstruye identidades desde códigos.
- Normaliza CRLF/CR a saltos de línea y admite marca BOM UTF-8.
- Devuelve una lista estructurada de errores en vez de depender de mensajes
  impresos o descartar errores silenciosamente.
- Rechaza caracteres desconocidos, identificadores mal formados, números con
  letras, cadenas sin cierre y comentarios sin cierre.
- La tabla léxica es informativa y contiene todas las ubicaciones por lexema.

### Sintáctico V2

- Recibe directamente los tokens completos del léxico V2.
- Conserva línea y columna en todos los nodos, incluyendo declaraciones por coma.
- Añade ubicaciones de operadores, inicializadores y variables leídas.
- Delega todas las comprobaciones de declaración y tipos al semántico.
- Acumula errores recuperables en declaraciones y sentencias; un error de
  cabecera o estructura exterior puede detener la fase. No promete reportar todos
  los errores sintácticos posibles ni eliminar todos los diagnósticos en cascada.
- No publica un AST como válido si se encontró algún error sintáctico.

### Semántico V3

- Reutiliza la tabla global, análisis de ramas, inicializadores, tipos y pila de V2.
- Usa la ubicación del operador que falla, aun si hay varios en una expresión.
- Localiza la variable dentro de `leer`, el inicializador y cada uso individual.
- Recibe únicamente el AST de la ejecución actual si las fases previas pasaron.
- Conserva los diagnósticos de cada fase en un único formato JSON.

## Gramática y reglas conservadas

```text
programa      → programa ID declarar declaraciones inicio sentencias fin
declaración   → TIPO ID (= valor)? (, ID (= valor)?)* ;
valor         → NUMERO | CADENA | BOOL | ID
sentencia     → ID = expresión ; | leer ( ID ) ; | imprimir ( expresión ) ; | si
si            → si ( condición ) entonces sentencias (sino sentencias)? fin
condición     → expresión (== | > | <) expresión
expresión     → término ((+ | -) término)*
término       → factor ((* | /) factor)*
factor        → NUMERO | CADENA | BOOL | ID | ( expresión )
```

Los tipos son `ent`, `cad`, `bool`; los booleanos son `verdadero` y `falso`.
Inicializadores compuestos, condiciones booleanas sin comparación y comparaciones
como valor de asignación siguen fuera de la gramática original. No se añaden
ciclos, funciones, impresiones especializadas, operadores unarios ni ámbitos locales.

Se registran todas las declaraciones globales antes de revisar sus inicializadores,
como en el semántico V2. No se analiza inicialización definida. La aritmética y el
orden requieren enteros; igualdad exige tipos iguales. Se comprueban tipos, no
valores: no se ejecuta el programa ni se detecta división por cero.

Las columnas son índices de caracteres en base 1; una tabulación cuenta como un
carácter. Los identificadores usan letras ASCII y dígitos, empezando por letra;
los números usan dígitos ASCII. Cadenas de una línea sin escapes y comentarios
de bloque no anidados. La igualdad entre cadenas o booleanos sigue pendiente de
contraste con el documento de práctica 1.

## Salidas

La ejecución completa escribe:

| Archivo | Contenido |
|---|---|
| progfte.sem.v3.json | Resultado, fase, errores, tokens, tablas, AST anotado y pila |
| progfte.sem.v3 | Árbol anotado legible o diagnósticos |
| progfte.ast.v2.json | AST anotado disponible después de sintaxis válida; null si falla antes |
| progfte.tok.v2.json | Ocurrencias de tokens y ubicaciones |
| progfte.tab.v2.json | Tabla léxica informativa |

Las salidas son versionadas y no sustituyen los formatos originales. Se sobrescriben
en cada ejecución, incluso ante un error de lectura: un fallo previo al semántico
deja el AST en `null`. No se leen archivos de resultados para alimentar otra fase.
Las CLI individuales generan `progfte.lex.v2.json` y `progfte.sin.v2.json`.

## Pruebas automáticas

`resultados_semantico_v3.json` contiene la descripción, resultado esperado,
observado y PASS/FAIL de cada comprobación. La suite incluye:

- 40 programas válidos/incorrectos y restricciones de gramática.
- 63 combinaciones de tipos y operadores, pasando por las tres fases.
- 15 comprobaciones de ubicación, recuperación, pila, ramas y responsabilidades.
- 4 comparaciones de estructura con ASTs producidos por el sintáctico original.
- 12 ejecuciones CLI desde otra carpeta, con éxito y distintos fallos, incluyendo UTF-8 inválido.
- 1 comprobación de hashes para preservar las versiones anteriores.

Resultado: **135/135 aprobadas**. Los casos negativos pasan cuando se
rechazan en la fase esperada. No es cobertura exhaustiva de todos los programas.

## Evaluación provisional

Con el alcance reducido acordado, las comprobaciones de tipos, variables globales,
aritmética, lectura/impresión general, asignaciones y ubicaciones tienen evidencia
automatizada. Estimación: funcionamiento **40/40**; código **16/20** por comentarios,
AST, tabla y pila; los otros 4 puntos requieren demostrar la explicación del código.
Subtotal técnico **56/60**, potencialmente 60/60 con exposición correcta.

Reporte PDF, explicación individual y entrega siguen pendientes de evaluación;
este README no sustituye el reporte formal. La nota depende de que el docente
acepte las exclusiones y las reglas de la práctica 1; no se afirma una nota oficial.
