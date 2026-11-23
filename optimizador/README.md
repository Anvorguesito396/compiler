# Optimizador de código intermedio

## Ejecución

Desde la raíz del proyecto:

```powershell
.\compilar_optimizado.bat
.\compilar_optimizado.bat --fuente progfte1.txt
python -B optimizador/Optimizador.py
python -B optimizador/pruebas_optimizador.py
```

El nuevo batch ejecuta la cadena V2 y luego el optimizador. El fuente predeterminado es el `progfte.txt` global. Las rutas relativas de argumentos se resuelven desde la raíz del proyecto. Los analizadores y los dos batches anteriores permanecen sin cambios.

La ejecución independiente del optimizador lee `codigo3D/output_v2/triplos_indirectos.json`. No recompila el fuente: para asegurar que la entrada esté actualizada se recomienda el nuevo batch.

## Archivos producidos

En `optimizador/output`:

- `codigo_optimizado.txt`: código de tres direcciones numerado, con temporales `tN` y etiquetas.
- `codigo_optimizado.json`: código optimizado en líneas numeradas y total de líneas.
- `triplos_optimizados.txt`: tabla de triplos alineada, con referencias entre paréntesis y fila `FIN`.
- `triplos_optimizados.json`: triplos con referencias y destinos recalculados, en formato apto para reoptimizar.
- `optimizacion.json`: instrucciones internas, cambios por pasada y cantidades antes/después.

La generación original continúa en `codigo3D/output_v2`, permitiendo comparar. Una compilación fallida invalida los productos optimizados de esa ejecución antes de terminar. Los códigos de salida son 0 al completar y distintos de 0 ante errores.

## Relación con Investigación Teórica Optimización

| Tema del PDF | Aplicación en este proyecto |
| --- | --- |
| Plegado de constantes, páginas 3 y 4 | Evalúa operaciones enteras, negaciones y comparaciones constantes. Nunca evalúa una división entre cero durante la optimización. |
| Identidades algebraicas, páginas 3 y 17 | Simplifica x+0, 0+x, x-0, x*1, 1*x y x/1. |
| Reducción por fuerza, páginas 4 y 18 | Sustituye 2*x y x*2 por x+x. Es opcional mediante `--sin-reduccion-fuerza`. No se promete una mejora de tiempo en una CPU concreta. |
| Números de valor y subexpresiones comunes, páginas 2, 3 y 11 | Identifica valores por definición y reutiliza cálculos disponibles sin cambios en los operandos. Funciona dentro y entre bloques cuando la información coincide en todas las rutas. No genera una imagen del DAG. |
| Equivalencia u = v (conmutatividad) | Para `+`, `*` y `==` se normaliza el orden de los operandos: `x=y+z; t=z+y;` reutiliza el primer cálculo y `t` queda como copia de `x`. No se aplica a `-` ni a `/`. |
| Propagación de copias, página 13 | Sustituye usos por un representante del mismo valor; las asignaciones y LEER producen nuevas definiciones. |
| Variables vivas y código muerto, páginas 13 y 24 | Analiza hacia atrás, une necesidades de sucesores y elimina definiciones no utilizadas únicamente cuando no pueden ocultar errores. |
| Código inalcanzable, páginas 15 y 16 | Simplifica condiciones constantes y elimina instrucciones sin una ruta desde la entrada. |
| Mirilla y flujo de control, páginas 16 y 17 | Evita saltos a la siguiente instrucción y encadena destinos de saltos incondicionales. Repite pasadas hasta estabilizarse. |
| Flujo de datos, páginas 23 a 25 | Combina información por intersección en uniones de rutas y utiliza la unión para variables vivas. |
| Costos, páginas 18 a 22 | Informa cantidad de instrucciones y cambios. No confunde reducción estática con tiempo medido o memoria real. |

Se normaliza el JSON a instrucciones de tres direcciones con destino explícito. Los temporales internos `@n` representan resultados inmutables. Las variables reciben una identidad nueva cuando cambia su valor. En un punto de unión solo se propaga un hecho si todos los caminos alcanzables coinciden. Esto evita conservar una constante anterior a `leer` o tomar el valor de una sola rama del condicional.

La eliminación de instrucciones usa `entrada = usos U (salida - definiciones)`. Se conservan las lecturas e impresiones, incluso si el valor leído termina sin utilizarse. Una operación con operandos posiblemente no inicializados permanece. Una división solo se puede eliminar como código muerto cuando se sabe que su divisor es una constante distinta de cero y sus operandos están definidos.

## Alcance y reglas de conservación

- Se preservan el orden y los valores de las impresiones, las solicitudes de lectura y los errores de variable sin valor o división entre cero. La memoria final no consultada por el programa no se considera observable; por eso se pueden quitar asignaciones que nunca se usan.
- Se usa división entera `//`, igual que el ejecutor de SemV4: por ejemplo, -7/2 da -4. No se transforma x/2 en x*0.5, ni se reasocia la división.
- Los enteros siguen el modelo de Python sin ancho fijo. No se aplican reglas de punto flotante o desbordamiento de enteros de máquina.
- No se implementan movimiento fuera de ciclos, variables de inducción, arreglos, apuntadores, llamadas o asignación de registros físicos. El lenguaje fuente no incluye esas construcciones ni existe una arquitectura destino definida. El optimizador rechaza saltos hacia atrás en un JSON externo; no elimina supuestos ciclos.
- No reordena instrucciones independientes. Así mantiene el orden de posibles errores y efectos de entrada/salida.
- La entrada debe ser una salida válida de V2, con índices contiguos y tabla indirecta identidad. No es un optimizador general de cualquier archivo de texto ni de tablas indirectas ya reordenadas.
- Los triplos optimizados incorporan `COPIA` para un resultado temporal copiado. Su valor se referencia con `[índice]`, igual que un cálculo. La asignación a variable conserva `(=, origen, destino)`. El listado textual muestra ambos como asignaciones normales.

## Ejemplo actual

El programa de ejemplo pasó de 19 a 12 instrucciones. El cálculo `7+8/8`, seguido de sumar 8, se transforma en `imprimir 16`. Después de `leer x`, el valor deja de ser constante; se conservan el cálculo posterior y la condición. Se elimina la inicialización de `yu` porque una lectura posterior la reemplaza antes de usarla.

## Verificación

`pruebas_optimizador.py` compara la ejecución de los triplos originales y optimizados, incluyendo eventos de E/S y errores. Ejecuta cada caso con reducción por fuerza activada y desactivada, comprueba otra optimización del resultado y verifica también el texto de tres direcciones en los casos no interactivos que terminan normalmente. Incluye 200 programas aleatorios con semilla fija y casos dirigidos de valores redefinidos, ramas, inicialización parcial, cadenas, booleanos, menos unario y división por cero.

El informe reproducible se guarda en `optimizador/resultados_pruebas.json`. Los resultados respaldan los casos ensayados y no constituyen una prueba formal de corrección para todas las entradas posibles.
