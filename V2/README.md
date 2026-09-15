# Compilador V2

> Implementación alternativa creada inicialmente con un alcance mayor al
> solicitado. No es la versión recomendada para continuar. El semántico V2 que
> respeta las fases originales está en `Semantico/AnalizadorSemanticoV2.py`; sus
> instrucciones y limitaciones están en `Semantico/README_V2.md`. Se conserva esta
> carpeta como referencia, pero no se utiliza desde el semántico compatible.

Versión independiente del compilador educativo. Los archivos originales de
`Lexico`, `Sintactico` y `Semantico` permanecen intactos. Requiere Python 3.10 o
posterior y solo utiliza su biblioteca estándar.

## Uso

Desde la raíz del repositorio:

```powershell
python -B V2/compilador.py V2/ejemplo.txt
python -B V2/pruebas.py
```

También se admite una ruta absoluta al programa fuente y `--salida DIRECTORIO`.
Las salidas predeterminadas se guardan junto al compilador, en `V2/salida`:

- `progfte.sem`: árbol jerárquico anotado o diagnósticos de la ejecución actual.
- `progfte.sem.json`: estado, fase, diagnósticos estructurados, AST, tabla y
  traza de la pila. Si falla el léxico o sintáctico, el AST es `null`.

El proceso devuelve 0 si no hay errores, 1 por errores del programa y 2 por
argumentos incorrectos o archivo fuente inaccesible. No utiliza archivos AST
anteriores. Las pruebas de CLI escriben únicamente en directorios temporales.
La suite conserva sus resultados esperados y observados en
`resultados_pruebas.json`.

## Alcance y decisiones del lenguaje

Se conservan palabras españolas, declaraciones globales, `ent`, `cad`, `bool`,
asignaciones, `leer`, `imprimir`, aritmética y `si/entonces/sino/fin` anidados.
No se incluyen ciclos, funciones ni impresiones especializadas, por el alcance
acordado. No hay declaraciones locales ni comprobación de inicialización
definida: una variable declarada puede leerse antes de asignarle un valor.

Las siguientes reglas son decisiones documentadas, pendientes de contraste con
el enunciado completo de la práctica 1:

- `+ - * /`: dos enteros producen `ent`; no hay concatenación ni conversiones.
- `< >`: dos enteros producen `bool`.
- `==`: operandos del mismo tipo producen `bool`, incluidos cadenas y booleanos.
- Un `si` acepta cualquier expresión de tipo `bool`, incluido un identificador.
- Las comparaciones pueden asignarse a booleanos o imprimirse.
- Los inicializadores admiten expresiones; solo ven variables declaradas antes.
  Se rechazan autorreferencias y referencias a declaraciones posteriores.
- No se calculan valores ni se detecta división por cero: esta fase comprueba
  tipos. La división conserva el tipo entero como en el analizador original.
- Los identificadores usan letras ASCII y dígitos, empezando por letra. No hay
  operadores unarios. Las cadenas no admiten saltos de línea ni escapes.
- Los comentarios `/* ... */` pueden ocupar varias líneas y no se anidan.

## Gramática implementada

```text
programa      = programa ID declarar declaracion* inicio sentencia* fin EOF
declaracion   = TIPO ID (= expresion)? (, ID (= expresion)?)* ;
sentencia     = ID = expresion ;
              | leer ( ID ) ;
              | imprimir ( expresion ) ;
              | si ( expresion ) entonces sentencia* (sino sentencia*)? fin
expresion     = suma ((== | < | >) suma)*
suma          = producto ((+ | -) producto)*
producto      = factor ((* | /) factor)*
factor        = NUMERO | CADENA | verdadero | falso | ID | ( expresion )
TIPO          = ent | cad | bool
```

Las repeticiones binarias asocian a la izquierda. Comparaciones encadenadas
normalmente son rechazadas por tipos (por ejemplo `1 < 2 < 3` compara bool con
ent). Los paréntesis se conservan mediante la jerarquía del AST.

## Secciones del código

1. `analizar_lexico`: reconoce tokens, ignora espacios/comentarios y conserva
   línea y columna de cada ocurrencia. Acumula errores léxicos.
2. `AnalizadorSintactico`: descenso recursivo que genera un AST con ubicaciones.
   Detiene esta fase ante el primer error sintáctico; no intenta recuperación.
3. `AnalizadorSemantico`: registra declaraciones en orden y recorre todas las
   sentencias y ramas. Acumula errores semánticos en una ejecución.
4. `_apilar` y `_pop`: evaluación de atributos en posorden con pila explícita.
   Cada literal o ID apila un tipo. Cada operador desapila dos tipos, valida,
   anota el resultado y lo apila. La llamada pública extrae ese resultado y
   deja la pila equilibrada. `traza_pila` registra todas las operaciones.
5. `arbol_texto`: muestra la estructura y las anotaciones sin aplanar operadores.
6. `compilar` y `main`: conectan las fases directamente y generan las salidas.

Ejemplo de acción semántica para una suma:

```text
visitar izquierda; visitar derecha
derecha.tipo = desapilar(); izquierda.tipo = desapilar()
si ambos son ent: resultado.tipo = ent
en otro caso: diagnóstico; resultado.tipo = error
anotar nodo; apilar resultado.tipo
```

El tipo `error` evita diagnósticos derivados de una causa ya reportada. Aun si
una condición es incorrecta, se revisan ambas ramas para encontrar otros errores.

## Correcciones respecto de V1

- Contrato único de nodos `si`, `entonces`, `sino` en todas las fases.
- Validación por operador, inicializadores y condiciones booleanas.
- Tokens directos: no se reconstruyen lexemas ni posiciones desde `.tok/.tab`.
- Línea y columna en cada diagnóstico semántico del código fuente.
- Pila semántica explícita, utilizada y comprobable.
- Árbol con ambas ramas, operadores y tipos de destinos.
- Salidas JSON y texto separadas; bloqueo de fases posteriores al fallar.
- Diagnósticos para expresiones ausentes/desconocidas y estado reiniciable.

## Reevaluación conforme al alcance acordado

Estimación técnica, no calificación oficial:

| Apartado | Resultado | Puntuación |
|---|---|---:|
| Funcionamiento (40%) | 5/5 provisional en el subconjunto acordado; 120 pruebas aprobadas | 40/40 |
| Código (20%) | 4 criterios demostrados: comentarios, AST, tabla y pila; exposición pendiente | 16/20 |
| Documentación (20%) | Este README y los resultados no sustituyen el reporte PDF exigido | Pendiente |
| Explicación (10%) | Debe evaluarse individualmente | Pendiente |
| Tiempo y forma (10%) | Entrega no comprobada | Pendiente |

Subtotal comprobable: **56/60** (93.3% del componente técnico). Con explicación
correcta del código puede subir a 60/60. Los otros 40 puntos no se asignan sin
evidencia. La evaluación supone que el docente acepta las exclusiones acordadas
y las reglas descritas arriba. La integración de las tres fases se comprueba
por CLI en pruebas; no se da por probado el enlace con módulos futuros.

Las pruebas cubren casos representativos y una matriz exhaustiva de los pares
de tipos para los siete operadores implementados; no demuestran ausencia de
todo fallo ni equivalen a cobertura exhaustiva del lenguaje.
