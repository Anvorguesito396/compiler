# Revisión del código intermedio

Fecha: 20 de octubre de 2026.

Se revisó REVISION DE CODIGO INTERMEDIO.pdf, de una página. Se ejecutaron 25 comprobaciones sobre copias exactas de compilar_todo.bat, entrega y codigo3D, en una carpeta temporal. Los hashes de los analizadores, el batch y progfte.txt permanecieron intactos. No se sobrescribieron las salidas de trabajo del usuario.

## Resultado

20 de 25 comprobaciones satisfactorias. Esta proporción describe estas pruebas, no una calificación oficial ni cobertura exhaustiva. Tres fallos corresponden a una misma causa: omisión de inicializaciones.

| Criterio | Resultado |
| --- | --- |
| Operaciones aritméticas binarias | Cumple en los casos probados: precedencia, paréntesis y asociación izquierda |
| Nombres, constantes y resultados temporales | Utiliza identificadores, literales y referencias [índice] a resultados de triplos |
| Triplos o cuádruplos | Genera triplos y una lista de índices indirectos |
| Salto condicional | Funciona con rama verdadera, falsa, sin sino y con anidamiento |
| Salto incondicional | Evita ejecutar sino después de entonces |
| Ejemplo con menos unario del PDF | No se admite: el parser rechaza -c |
| Listado de código de tres direcciones separado | No se genera: solo se presentan triplos en texto y JSON |
| for o while | Fuera del lenguaje acordado; el PDF condiciona su inclusión a que estén contemplados |

La lista de nueve formas comunes de instrucciones es material explicativo. No se interpreta por sí sola como obligación de implementar procedimientos, arreglos o apuntadores ausentes del lenguaje.

## Fallos reproducibles y solución propuesta

1. **Valores iniciales omitidos.** `ent x=7; inicio imprimir(x);` produce IMPRIMIR x sin asignar 7 previamente. Ocurre también con cadenas y booleanos. `generar` solo procesa `ast['sentencias']`, omitiendo `declaraciones`. Emitir las asignaciones de los inicializadores antes de las sentencias. No asignar valores arbitrarios a declaraciones sin inicializador; aclarar además la semántica de referencias adelantadas.
2. **Menos unario.** El ejemplo `a=b*-c+b*-c;` falla en sintaxis. Incorporar una producción de factor unario, su nodo, validación de tipo entero y traducción a un triplo de negación. No basta con modificar únicamente el generador. Si queda fuera del alcance aprobado, confirmar con el docente que admite una expresión binaria alternativa.
3. **Resultados anteriores después de un fallo.** El batch detiene correctamente la cadena, pero los archivos triplos_indirectos.txt y .json de la compilación anterior permanecen sin invalidarse. Al comenzar una compilación, invalidar explícitamente esos dos productos o guardar un estado de ejecución que impida confundirlos con resultados actuales.
4. **Presentación para la revisión.** El PDF muestra código de tres direcciones junto a la representación tabular. Para cubrir esa presentación de forma inequívoca, agregar un listado con temporales y etiquetas, derivado de los mismos triplos. Las referencias [índice] ya son resultados temporales implícitos; el problema es la ausencia del listado separado, no la ausencia de temporales explícitos T1.

## Saltos del fuente actual

La comparación ocupa el índice 13; JMPF ocupa el 14 y apunta al 17, inicio de sino. El JMP del índice 16 apunta al 18, final del programa. El destino 18 es una salida válida del bloque, aunque la última instrucción almacenada tenga índice 17; conviene representarlo con una etiqueta final al mostrar código de tres direcciones.

El generador utiliza (=, origen, destino). Es una convención diferente del ejemplo de triplos del PDF, pero puede ser coherente si se documenta. No se contó como fallo semántico.

## Método y reproducción

```powershell
python -B pruebas_codigo_intermedio/verificar.py
```

El script ejecuta el batch real copiado, recoge retorno y diagnósticos, revisa referencias a resultados anteriores y destinos de salto, y simula los triplos de los casos con salidas conocidas. Los casos de división usan cocientes exactos para no atribuir al generador una política de redondeo que no especifica. El fuente actual se verifica por compilación y referencias, sin simular sus instrucciones LEER.

`resultados.json` incluye fuente, salida de consola, errores, triplos y resultado esperado/observado cuando corresponde. Las pruebas negativas pasan si la cadena rechaza la entrada en la fase esperada.

El intérprete de pruebas trata las variables sin asignación como desconocidas. No hay una inicialización externa documentada en los productos generados; por eso la omisión de declaraciones inicializadas es un fallo de conservación del significado.
