# Resultado de pruebas extensivas

## Conclusión

No se puede afirmar que todo esté correcto. Se encontró un fallo reproducible del optimizador al reutilizar expresiones después de uniones de ramas, una discrepancia anterior del generador en el orden de evaluación de errores y dos casos de JSON dañado sin diagnóstico controlado. No se modificó la implementación de producción durante esta revisión.

## Resultados

| Comprobación | Resultado |
| --- | --- |
| Equivalencia entre triplos originales y versiones optimizadas | 30,810 de 30,818 |
| Equivalencia entre el AST y los triplos originales | 30,566 de 30,818 |
| Coincidencia completa entre AST, triplos, texto y segunda optimización | 30,558 de 30,818 |
| Suite anterior del optimizador | 480 de 480 |
| Integración y manejo de fallos de compilación | 9 de 9 |
| JSON dañado rechazado sin productos válidos | 6 de 6 |
| JSON dañado rechazado con diagnóstico controlado, sin traceback | 4 de 6 |

Estas cifras tienen cobertura superpuesta; no deben sumarse como casos independientes. Las 30,818 comparaciones corresponden a 5,000 programas aleatorios, varios conjuntos de entradas, dos configuraciones de reducción por fuerza y casos dirigidos. Ocho comparaciones fallidas del optimizador pertenecen a tres programas aleatorios distintos. La semilla es 6142026 y el archivo progfte.txt del usuario conservó su hash.

## Fallo prioritario del optimizador

Caso reducido: `contraejemplos/cambio_entre_ramas.txt`. Con entrada -1, el original imprime -3; el optimizado imprime -6.

Después del primer condicional, b puede valer 2 o 6. Se calcula -b. Un segundo condicional puede cambiar b a 3; por ello, la última negación debe volver a calcularse. El optimizador reutiliza la negación anterior y elimina la asignación b=3 como consecuencia.

La causa está en el análisis de valores disponibles: `interseccion` elimina el valor de una variable si las ramas no coinciden. `numero` representa después ese valor como `('desconocido', nombre)`. Esa misma representación reaparece tras otra unión aunque la variable haya cambiado. El análisis de subexpresiones comunes la trata incorrectamente como el mismo valor.

Corrección propuesta: no reutilizar una expresión si alguno de sus operandos carece de una identidad de valor demostrada, o asignar identidades de unión distintas y transportar correctamente las definiciones de alcance. Añadir este contraejemplo como regresión antes de corregir y volver a ejecutar toda la batería después.

Se guardaron además los tres programas reducidos automáticamente y sus resultados en `contraejemplos/caso_2203.*`, `caso_2957.*` y `caso_3182.*`.

## Discrepancia anterior a la optimización

Hay 252 comparaciones donde el AST y los triplos originales difieren en el primer error observado. Por ejemplo, si b y c no tienen valor, `imprimir(b + (c + 3));` lee primero b en el intérprete del AST. El generador emite primero la suma c+3 y los triplos detectan primero c. También pueden intercambiarse un error de variable sin valor y uno de división entre cero.

El optimizador conserva esos eventos del código intermedio en estos casos; la diferencia ya fue introducida por el generador. Hay que decidir y documentar el orden de evaluación del lenguaje. Para igualar el ejecutor del AST, el generador tendría que materializar la lectura del operando izquierdo antes de emitir el subárbol derecho cuando resulte necesario.

## Validación de JSON

Si un elemento de `triplos` es null o una lista, `leer_triplos` llama a `.get` sin verificar primero que sea un diccionario. Se produce AttributeError. El proceso termina sin una optimización válida, pero imprime una excepción interna.

Corrección propuesta: validar el tipo de cada registro antes de acceder a sus campos y emitir ValueError con índice y descripción del registro incorrecto.

## Qué se comprobó

- Operaciones con signos y divisores cero; enteros grandes.
- Negaciones, constantes, identidades y reducción por fuerza activada/desactivada.
- Lecturas repetidas, solicitudes de entrada, copias y redefiniciones.
- Cadenas vacías, espacios, caracteres Unicode y texto parecido a instrucciones.
- Booleanos y comparaciones.
- Condicionales hasta tres niveles, variables definidas solo en una rama y rutas inalcanzables.
- Conservación de errores y del orden de entrada/salida.
- Índices y referencias de triplos, destinos de salto y texto de tres direcciones.
- Aplicación del optimizador una segunda vez.
- AST ejecutado por un intérprete independiente como referencia adicional.

## Reproducción

```powershell
python -B optimizador/pruebas_extensivas.py
python -B optimizador/pruebas_optimizador.py
python -B optimizador/pruebas_integracion.py
python -B optimizador/reducir_fallos.py
```

La suite extensiva devuelve código de salida 1 mientras existan discrepancias. `resultados_extensivos.json` conserva las entradas, las fuentes de los casos fallidos y las cuatro secuencias de eventos comparadas. `resultados_entradas_invalidas.json` conserva los diagnósticos de las pruebas de JSON dañado.
