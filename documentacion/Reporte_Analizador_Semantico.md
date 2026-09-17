
# Portada

INSTITUTO TECNOLÓGICO DE CD. GUZMÁN

Departamento de Sistemas y Computación

Reporte de práctica · Implementación y verificación

Integración del léxico V2, sintáctico V2 y semántico V3

| Dato de identificación | Información |
| --- | --- |
| Número de práctica | [Completar por el equipo] |
| Materia | [Completar por el equipo] |
| Grupo | [Completar por el equipo] |
| Integrantes y matrículas | [Completar nombres y matrículas] |
| Docente | Marco Antonio Guzmán S. (según rúbrica) |
| Fecha de elaboración | 16 de septiembre de 2026 |

Versión técnica para revisión. Completar los datos de portada y las conclusiones personales antes de la entrega.

La identificación institucional y del docente se toma de la rúbrica proporcionada [2].


# Índice

| Sección | Página |
| --- | --- |
| Portada | 1 |
| Índice | 2 |
| 1. Introducción y objetivos | 3 |
| 1.1 Antecedentes | 4 |
| 2. Formato del lenguaje | 5 |
| 3. Gramática implementada | 6 |
| 4. Desarrollo y arquitectura | 7 |
| 5. Esquemas de traducción: léxico y sintaxis | 8 |
| 6. Acciones semánticas de las sentencias | 9 |
| 7. Expresiones y pila semántica | 10 |
| 8. Árbol anotado de una expresión | 11 |
| 9. Condicionales y árbol anotado | 12 |
| 10. Implementación y ejecución | 13 |
| 11. Pruebas y resultados | 14 |
| 12. Diagnósticos y limitaciones | 15 |
| 13. Conclusiones | 16 |
| 14. Referencias y preparación de entrega | 17 |

Las referencias [1] a [6] se identifican en la última sección. Los ejemplos de código pertenecen al lenguaje del proyecto; los algoritmos con asignaciones de atributos son pseudocódigo explicativo.


# 1. Introducción y objetivos

El análisis semántico representa la siguiente etapa del proyecto de compilador desarrollado en las prácticas anteriores. Su principal función consiste en verificar que las instrucciones, además de respetar la gramática del lenguaje, utilicen correctamente las variables y los tipos de datos. Para ello se toma el árbol construido durante el análisis sintáctico y se incorporan atributos que describen el tipo de cada expresión.

```text
ent x;
cad yu = "Hola mundo";
...
x = 7 + 8 / 8;   /* Tipos compatibles. */
x = yu + 8;      /* cad + ent: error semantico. */
```

En este proyecto se implementó un analizador semántico en Python que recorre el árbol de sintaxis abstracta (AST), consulta una tabla de símbolos y utiliza una pila para procesar tipos [1]. El módulo se enfoca en declaraciones, asignaciones, operaciones aritméticas, comparaciones y sentencias básicas. En el ejemplo anterior, ambas asignaciones tienen una estructura válida; sin embargo, yu + 8 se rechaza porque combina una cadena con un entero.

## Objetivo general

Implementar y verificar un analizador semántico integrado que compruebe declaraciones, compatibilidad de tipos y sentencias condicionales, y produzca diagnósticos con ubicación y un árbol anotado.

## Objetivos específicos

1. Conservar la gramática y los nombres de nodos del proyecto.
2. Registrar variables en una tabla de símbolos global.
3. Aplicar reglas de tipos a expresiones, inicializaciones y asignaciones.
4. Recorrer ambas ramas de los condicionales y sus anidamientos.
5. Usar una pila semántica y conservar línea y columna.
6. Verificar resultados con programas válidos, negativos y pruebas automáticas.

## Alcance de la práctica documentada

Se incluyen los tipos ent, cad y bool; declaraciones, lectura, impresión general, aritmética y si/sino. Por el alcance acordado del proyecto no se implementan ciclos, funciones ni las variantes printInt/printBool. La rúbrica [2] las menciona; su exclusión debe ser aceptada por el docente. La documentación sintáctica previa [6] aporta los antecedentes; no sustituye el enunciado completo de la práctica 1.


# 1.1 Antecedentes

El desarrollo del analizador semántico se apoya directamente en los resultados obtenidos durante las fases léxica y sintáctica. En la documentación de la práctica anterior [6] se describe un analizador descendente predictivo LL(1), encargado de reconocer declaraciones, expresiones aritméticas, condicionales y operaciones de entrada y salida. Su resultado principal es un árbol que organiza jerárquicamente los elementos del programa.

## Integración de las etapas anteriores

En aquella versión, el analizador léxico generaba los archivos .tok y .tab. El sintáctico recuperaba los lexemas mediante un mapa de códigos y el diccionario LEXEMA_A_TIPO, y almacenaba el árbol en un archivo .sin. Este proceso permitía relacionar los identificadores y literales con las reglas de la gramática [6].

La integración actual conserva el lenguaje y la estructura de sus nodos, pero transmite los datos directamente en memoria: el léxico V2 entrega tokens con tipo, lexema, línea y columna; el sintáctico V2 construye el AST; y el semántico V3 recibe ese árbol para verificar sus tipos [1]. Los archivos de salida quedan como evidencia de la ejecución.

## De la estructura a la compatibilidad de tipos

Las reglas E, T y F del sintáctico establecen la precedencia de suma, resta, multiplicación y división. Como F admite números, identificadores, cadenas y booleanos, reconocer una expresión no garantiza que sus operandos sean compatibles. Esta diferencia da origen a la comprobación semántica: se conserva la estructura reconocida y se verifica qué operaciones permite cada tipo.

Por ejemplo, x = yu + 8; respeta el orden identificador, asignación, expresión y punto y coma. Si yu fue declarada como cad, la suma debe generar un diagnóstico. De manera similar, una variable puede aparecer en una posición gramatical correcta sin haber sido declarada. Aunque la documentación anterior menciona esta última revisión dentro del parser, en la cadena actual corresponde al analizador semántico.

## Continuidad del proyecto

Se mantienen las declaraciones globales, los bloques si/sino y la representación del árbol mediante ramas. A esta base se agregan la tabla semántica de nombres y tipos, las reglas de compatibilidad, la pila de tipos y los atributos del árbol anotado. La tabla léxica de lexemas y la tabla semántica cumplen funciones diferentes: la primera describe el texto reconocido y la segunda permite validar el uso de las variables.


# 2. Formato del lenguaje

| Elemento | Formato y significado |
| --- | --- |
| Programa | programa ID, declarar, declaraciones, inicio, sentencias, fin. |
| Tipos | ent: entero; cad: cadena; bool: verdadero o falso. |
| Identificadores | [a-zA-Z][a-zA-Z0-9]*. Inician con letra ASCII; distinguen mayúsculas de minúsculas. |
| Números | [0-9]+. La gramática no incluye signo unario ni números decimales. |
| Cadenas | Texto entre comillas dobles, en una sola línea. No hay secuencias de escape. |
| Comentarios | /* ... */; pueden ocupar varias líneas y no se anidan. |
| Separadores | Punto y coma al terminar declaraciones, asignaciones, leer e imprimir; coma para declarar varias variables. |
| Operadores | Aritméticos: +, -, *, /. Relacionales: ==, >, <. Asignación: =. |

## Palabras reservadas

```text
programa  declarar  inicio  fin
ent  cad  bool
leer  imprimir
si  entonces  sino
verdadero  falso
```

## Declaraciones e instrucciones

```text
ent x, precio = 20;
cad mensaje = "Hola mundo";
bool activo = verdadero;
leer(x);
x = (x + precio) * 2;
imprimir(mensaje);
```

Los inicializadores solo admiten un literal o identificador. Las expresiones entre paréntesis se permiten en el cuerpo. En un si se requiere una comparación explícita entre dos expresiones. Por ejemplo, si (activo == verdadero) es admitido, mientras que si (activo) no pertenece a la gramática actual.

El léxico normaliza CRLF/CR y reconoce BOM UTF-8. Las posiciones son base 1; una tabulación cuenta como un carácter. Los patrones regulares se aplican con re [3], mientras que cadenas y comentarios se recorren con reglas específicas.


# 3. Gramática implementada

La siguiente notación EBNF describe las producciones efectivas del sintáctico V2 [1]. Las comillas distinguen terminales; {A} significa cero o más repeticiones y [A] indica una parte opcional. EOF es el fin de la entrada.

```text
programa = "programa" ID "declarar" {declaracion}
           "inicio" {sentencia} "fin" EOF ;

declaracion = TIPO variable {"," variable} ";" ;
variable = ID ["=" valor] ;
valor = NUMERO | CADENA | BOOL | ID ;
TIPO = "ent" | "cad" | "bool" ;
BOOL = "verdadero" | "falso" ;

sentencia = asignacion | lectura | impresion | condicional ;
asignacion = ID "=" expresion ";" ;
lectura = "leer" "(" ID ")" ";" ;
impresion = "imprimir" "(" expresion ")" ";" ;

condicional = "si" "(" condicion ")" "entonces"
              {sentencia} ["sino" {sentencia}] "fin" ;
condicion = expresion opRel expresion ;
opRel = "==" | ">" | "<" ;

expresion = termino {("+" | "-") termino} ;
termino = factor {("*" | "/") factor} ;
factor = NUMERO | CADENA | BOOL | ID
         | "(" expresion ")" ;
```

## Precedencia y asociación

La separación entre expresión, término y factor hace que multiplicación y división se agrupen antes que suma y resta. Los operadores del mismo nivel se reducen de izquierda a derecha. Los paréntesis crean una expresión interna y cambian la agrupación.

```text
7 + 8 / 8       se agrupa como 7 + (8 / 8)
(7 + 8) / 3     conserva primero la suma interna
8 - 3 - 1       se reduce como (8 - 3) - 1
```

Los bloques terminan con fin, sin punto y coma. El programa exige el fin exterior y el fin de cada condicional. No se admiten declaraciones dentro de las ramas ni una comparación como expresión de asignación. Estas restricciones preservan la gramática del proyecto, no son errores pendientes de corregir.


# 4. Desarrollo y arquitectura

El módulo de análisis semántico se desarrolló como continuación del analizador sintáctico. Su propósito es recorrer una estructura ya reconocida por la gramática y comprobar las relaciones entre sus tipos. La implementación se organizó por versiones para conservar los analizadores iniciales y distinguir las responsabilidades de cada fase. El flujo general se presenta a continuación:

| Fase | Entrada | Resultado válido |
| --- | --- | --- |
| Léxico V2 | Texto original | Lista Token(tipo, lexema, linea, columna). |
| Sintáctico V2 | Tokens completos | AST con declaraciones, sentencias y ubicaciones. |
| Semántico V3 | AST válido | Tabla semántica, tipos inferidos, diagnósticos y pila. |
| Presentación | Resultado de la cadena | JSON estructurado y árbol o errores en texto. |

```text
FUENTE
  │
  ├── Léxico V2 ── error léxico → detener
  │       │ tokens válidos
  │       ▼
  ├── Sintáctico V2 ── error sintáctico → detener
  │       │ AST válido
  │       ▼
  └── Semántico V3 → errores o árbol anotado
```

## Responsabilidad de cada estructura

La tabla léxica reúne lexemas y sus ocurrencias; es informativa. La tabla semántica relaciona nombres de variables con tipos declarados. El AST representa relaciones jerárquicas; la pila semántica almacena temporalmente tipos al reducir operadores. Son estructuras con propósitos distintos.

## Relación entre V2 y V3 del semántico

V3 hereda la clase del semántico V2: conserva la tabla global, las validaciones de sentencias y la pila. Especializa la ubicación de cada variable, inicializador y operador. Por eso debe distribuirse también Semantico/SemV2/AnalizadorSemanticoV2.py junto con V3.

El programa no interpreta leer ni imprimir: los valida. Tampoco selecciona una rama por el valor de la condición; recorre ambas para detectar errores de tipos. No genera código máquina ni código intermedio.


# 5. Esquemas de traducción: léxico y sintaxis

En este proyecto, “traducción” significa transformar el fuente en tokens, luego en AST y finalmente en atributos de tipos. Los esquemas siguientes expresan las acciones de la implementación; no representan un generador de código ejecutable.

## Esquema léxico

```text
si se reconoce un lexema válido:
    token = (categoría, lexema, línea, columna)
    agregar token a la secuencia
si es espacio o comentario:
    avanzar conservando línea y columna; no emitir token
si no pertenece al lenguaje:
    registrar diagnóstico léxico; avanzar
al terminar: emitir EOF
```

Los identificadores se reclasifican consultando las palabras reservadas. Se reconoce == antes que =. Dentro de una cadena, los caracteres /* no abren comentarios. Un número unido a letras, como 12abc, se reporta como inválido en lugar de dividirlo en tokens aceptables [1,3].

## Esquema de construcción del AST

| Producción o regla | Acción de traducción |
| --- | --- |
| programa | Crear nodo programa con nombre, declaraciones y sentencias. |
| declaración / variable | Agregar nombre, tipo_dato y valor; conservar ubicación del ID y del inicializador. |
| asignación | Crear asignacion(variable, expresion) en la posición del destino. |
| leer / imprimir | Crear leer(variable) o imprimir(expresion). |
| si / condición | Crear si(condicion, entonces, sino). condición contiene [izquierda, operador, derecha]. |
| expresión / término | Crear hijos alternados: [operando, operador, operando, ...]. Guardar posiciones de operadores. |
| factor | Envolver un número, cadena, booleano, ID o expresión entre paréntesis. |

Las reglas de sintaxis no consultan si un ID está declarado. Ante errores se recuperan sentencias cuando es posible, pero parsear() devuelve None si existe cualquier diagnóstico sintáctico. No se entrega ese árbol parcial al semántico.


# 6. Acciones semánticas de las sentencias

Sea Γ la tabla global de símbolos: Γ(nombre) devuelve el tipo declarado. El atributo tipo_inferido se agrega a los nodos analizados. El marcador error permite continuar el recorrido sin inventar un tipo válido.

| Construcción | Acción semántica |
| --- | --- |
| Declaración | Si el nombre existe, reportar duplicidad y conservar la primera entrada. Si no existe, registrar Γ(nombre) = tipo_dato. |
| Inicialización | Obtener tipo del lexema literal o de Γ(ID); compararlo con tipo_dato. Guardar tipo_inicializador. |
| Asignación | Buscar tipo del destino, evaluar la expresión y exigir igualdad de tipos. Anotar el tipo declarado del destino. |
| leer(ID) | Comprobar que ID exista y anotar su tipo. Se aceptan los tres tipos. |
| imprimir(E) | Evaluar E. Se aceptan ent, cad o bool si la expresión es válida. |
| si(C) / sino | Evaluar C y exigir bool; recorrer entonces y sino, incluidos anidamientos. |

## Orden del análisis

```text
limpiar tabla, errores y pila
para cada declaración: registrar nombre y tipo
para cada declaración con valor: validar inicializador
para cada sentencia: aplicar su regla semántica
```

Registrar todas las declaraciones antes de revisar los valores conserva el ámbito global del proyecto. En consecuencia, una inicialización puede referirse a un nombre declarado después. No se comprueba si una variable ya recibió un valor en tiempo de ejecución ni se prohíbe una autorreferencia solo por su orden.

## Compatibilidad de asignación

```text
tipoDestino = Γ(ID)
tipoExpresion = evaluar(E)
si ninguno es error y tipoDestino != tipoExpresion:
    registrar incompatibilidad de tipos
```

Una asignación rechazada puede conservar tipo_inferido del destino, por ejemplo ent. Esa anotación describe la variable; no significa que toda la sentencia sea válida. La aprobación global depende del campo exito y de la lista de errores.


# 7. Expresiones y pila semántica

| Expresión | Condición de validez | Tipo resultante |
| --- | --- | --- |
| NUMERO / CADENA / BOOL | Literal clasificado por el sintáctico | ent / cad / bool |
| ID | ID pertenece a Γ | Γ(ID) |
| factor(E) | Heredar atributo del hijo | tipo(E) |
| E + E, E - E, E * E, E / E | Ambos operandos ent | ent |
| E > E, E < E | Ambos operandos ent | bool |
| E == E | Ambos operandos del mismo tipo | bool |
| Operando con error | Propagar diagnóstico ya detectado | error |

## Esquema de traducción de expresiones

```text
F → NUMERO { F.tipo = ent; anotar(F); apilar(ent); }
F → CADENA { F.tipo = cad; anotar(F); apilar(cad); }
F → BOOL   { F.tipo = bool; anotar(F); apilar(bool); }
F → ID     { F.tipo = buscar(Γ, ID); apilar(F.tipo); }
E → E1 op E2
    visitar(E1); visitar(E2);
    derecha = desapilar(); izquierda = desapilar();
    E.tipo = comprobar(op, izquierda, derecha);
    anotar(E); apilar(E.tipo);
```

La pila sigue el orden último en entrar, primero en salir. El operando derecho se extrae antes que el izquierdo. La implementación usa append y pop sobre una lista de Python, patrón descrito en la documentación de estructuras de datos [5].

## Secuencia ilustrativa para 7 + 8 / 8

| Acción relevante | Pila de tipos (base a la izquierda) |
| --- | --- |
| Leer 7, 8 y 8 | [ent, ent, ent] |
| Reducir 8 / 8 | [ent, ent] |
| Reducir la suma | [ent] |
| Devolver tipo de la expresión | [] |

La tabla muestra las reducciones esenciales; la traza real también registra apilados y desapilados de nodos envolventes. La división se clasifica como ent según la regla del proyecto; no se calcula un cociente ni se detecta división por cero.


# 8. Árbol anotado de una expresión

Ejemplo: ent x; y la sentencia x = 7 + 8 / 8;. El árbol siguiente se obtuvo con arbol_texto() de V3 sobre el nodo de asignación. Se conserva la jerarquía real del parser y sus atributos [1].

```text
asignacion x [ent]
└── expresion:
    └── expresion  [ent]
        └── hijos:
            ├── termino  [ent]
            │   └── hijos:
            │       └── factor  [ent]
            │           └── hijo:
            │               └── numero 7 [ent]
            ├── MAS
            └── termino  [ent]
                └── hijos:
                    ├── factor  [ent]
                    │   └── hijo:
                    │       └── numero 8 [ent]
                    ├── DIV
                    └── factor  [ent]
                        └── hijo:
                            └── numero 8 [ent]
```

La división pertenece al segundo término. Sus dos números son ent, por lo que el término es ent. La expresión suma dos términos enteros y también resulta ent. Finalmente, el destino x es ent y la asignación es compatible.

tipo_inferido es una anotación de tipo, no el valor numérico de la expresión. La representación con ramas facilita inspeccionar la precedencia y conserva todos los niveles de expresión, término y factor.


# 9. Condicionales y árbol anotado

Un condicional contiene una expresión de comparación y dos listas de sentencias. El siguiente programa breve usa las tres categorías de datos y una rama sino:

```text
programa ejemplo
declarar
    ent x = 7;
    cad texto = "Hola mundo";
    bool activo = verdadero;
inicio
    si (x > 0) entonces
        imprimir(texto);
    sino
        activo = falso;
    fin
fin
```

```text
si
├── condicion: > [bool]
│   ├── x [ent]
│   └── 0 [ent]
├── entonces:
│   └── imprimir [cad]
│       └── texto [cad]
└── sino:
    └── asignacion activo [bool]
        └── falso [bool]
```

Figura explicativa simplificada: omite los envoltorios expresión/término/factor para concentrarse en las ramas. La salida real incluye esos nodos, como se mostró en la sección anterior.

## Acciones durante el recorrido

Primero se obtiene el tipo de x y de 0; la comparación > entre enteros da bool. Después se verifica imprimir(texto) y la asignación activo = falso. El recorrido examina ambas ramas sin calcular si x > 0 es verdadero. Si una rama contiene otro si, se aplica recursivamente el mismo procedimiento.

El parser exige un operador relacional en la condición. Por eso si (7) o si (activo) se rechazan en sintaxis antes de la comprobación booleana. El chequeo semántico de bool sigue disponible para el AST, pero los ejemplos del lenguaje fuente deben respetar su gramática.


# 10. Implementación y ejecución

| Archivo / clase | Responsabilidad |
| --- | --- |
| Lexico/AnalizadorLexicoV2.py | analizar_lexico y tabla_lexica: reconocimiento y ocurrencias. |
| Sintactico/AnalizadorSintacticoV2.py | AnalizadorSintactico: consumir, r_programa, r_sentencia, r_condicion y expresiones. |
| Semantico/SemV2/AnalizadorSemanticoV2.py | Clase base: tabla, inicialización, sentencias, diagnósticos y pila. |
| Semantico/SemV3/AnalizadorSemanticoV3.py | Ubicaciones precisas, compilar, formatear_diagnostico, arbol_texto y salidas. |

Se utiliza Python y su biblioteca estándar. Desde la raíz del repositorio se puede ejecutar el siguiente comando; para evitar confusiones con el archivo predeterminado se indica siempre --fuente:

```text
python -B Semantico/SemV3/AnalizadorSemanticoV3.py --fuente progfte1.txt
```

El archivo predeterminado de la revisión consultada es progfte2.txt; --fuente permite elegir otro.

| Salida en Semantico/SemV3/output | Contenido |
| --- | --- |
| progfte.sem.v3.json | Resultado completo: exito, fase, errores, tokens, tablas, AST y traza. |
| progfte.sem.v3 | Árbol legible si hay éxito; diagnósticos si hay errores. |
| progfte.ast.v2.json | AST anotado si la sintaxis fue válida; null si falló antes. |
| progfte.tok.v2.json | Tokens con sus ubicaciones. |
| progfte.tab.v2.json | Tabla informativa de lexemas y ocurrencias. |

Las salidas se reemplazan en cada ejecución; no se usan como entrada de otra fase. JSON permite conservar diccionarios y listas para inspección posterior [4]. El código de salida es 0 si hay éxito, 1 por errores del fuente o de entrada y 2 por argumentos CLI incorrectos.

Si hay errores semánticos, el JSON aún conserva el AST analizado para diagnóstico; el archivo de texto muestra los errores. El mensaje “No se genera árbol semántico anotado” se refiere a la presentación de éxito, no a la ausencia absoluta del AST en JSON.


# 11. Pruebas y resultados

Las suites se ejecutaron nuevamente el 16 de septiembre de 2026. Los resultados se leen de los archivos generados por las pruebas [1]. Un caso negativo aprueba cuando se rechaza con el diagnóstico o la fase esperados; PASS no significa que ese programa fuente sea válido.

| Suite | Resultado | Interpretación |
| --- | --- | --- |
| Semántico V2 | 93 / 93 | Compatibilidad con fases originales y reglas sobre AST. |
| Cadena V2 / V2 / V3 | 142 / 142 | Fuente, tipos, ubicaciones, compatibilidad y comandos CLI. |

| Grupo de la suite V3 | Casos |
| --- | --- |
| Programas válidos y negativos; restricciones gramaticales | 40 |
| Mensajes de V1 y formato visible | 7 |
| Siete operadores × tres tipos izquierdos × tres derechos | 63 |
| Ubicaciones, recuperación, pila y árbol | 15 |
| Compatibilidad de AST con el sintáctico original | 4 |
| Interfaces CLI y fallos de entrada | 12 |
| Integridad de versiones anteriores durante las pruebas | 1 |

| Fuente adicional | Resultado observado |
| --- | --- |
| progfte1.txt | Válido: 0 errores en la cadena completa. |
| progfte2.txt | 30 errores semánticos. |
| progfte2_sintactico.txt | 8 errores sintácticos; semántica no ejecutada. |
| progfte2_lexico.txt | 6 errores léxicos; sintaxis y semántica no ejecutadas. |

Los 142 y 93 casos pertenecen a suites distintas, con cobertura parcialmente superpuesta; no se presentan como 235 casos únicos. Las cuatro comprobaciones de fuentes son evidencia adicional y no alteran esos contadores.

La ejecución puede repetirse con python -B Semantico/SemV3/pruebas_semantico_v3.py. El informe detallado está en Semantico/SemV3/output/resultados_semantico_v3.json. Las pruebas no garantizan ausencia de todo error posible.


# 12. Diagnósticos y limitaciones

Cada diagnóstico conserva fase, línea, columna y mensaje. Las cadenas semánticas equivalentes a V1 se mantienen; los nuevos casos siguen el mismo estilo. Algunos ejemplos reales de progfte2.txt se resumen a continuación:

| Línea:columna | Diagnóstico |
| --- | --- |
| 9:42 | Variable 'x' declarada múltiple veces. |
| 11:60 | Incompatibilidad de tipos en asignación a 'maloEntero'. No se puede asignar 'cad' a una variable de tipo 'ent'. |
| 30:15 | Variable 'destinoNoDeclarado' no declarada. |
| 31:20 | Variable 'lecturaNoDeclarada' no declarada en lectura. |
| 36:25 | Operación aritmética con tipos incompatibles (no enteros). |
| 42:21 | Comparación con tipos incompatibles. No se puede aplicar 'MENOR' entre 'ent' y 'cad'. |

## Recuperación y propagación

El léxico acumula errores y la cadena se detiene antes de la sintaxis si hay alguno. El sintáctico intenta continuar en límites de declaración o sentencia; si registra errores, devuelve None. El semántico sigue recorriendo sentencias y ambas ramas, pero propaga error para no agregar incompatibilidades derivadas de un mismo operando inválido.

## Límites del alcance comprobado

No se evalúan valores, división por cero, variables sin inicializar ni flujo de ejecución. Hay un único ámbito global. No se aceptan funciones, ciclos ni operadores distintos de los documentados. La recuperación sintáctica es acotada y puede producir mensajes derivados de una entrada muy incompleta.

Las pruebas con fuentes no cubren todas las formas de corrupción manual de un JSON. Existen comprobaciones de nodos inválidos, pero no se afirma una validación exhaustiva del esquema AST. Los errores de entrada, como un archivo inexistente, no tienen una línea del lenguaje que pueda atribuirse.

La rúbrica [2] incluye elementos fuera del alcance acordado y remite a la práctica 1. Antes de entregar, deben confirmarse esas decisiones con el docente; el resultado de las pruebas no sustituye esa aprobación.


# 13. Conclusiones

## Conclusión general

El desarrollo del analizador semántico permitió extender la validación estructural realizada en la práctica anterior. A partir del árbol sintáctico se incorporó la comprobación de declaraciones y tipos, lo que permite identificar instrucciones que respetan la gramática, pero contienen operaciones incompatibles. Un caso representativo es la suma de una cadena con un entero: su forma es reconocida por el parser y su incompatibilidad se detecta durante el recorrido semántico.

Las correcciones de ubicación y comunicación entre fases resuelven problemas que no podían tratarse únicamente cambiando mensajes del semántico. El paso directo de tokens y AST evita depender de resultados antiguos; la separación de errores por fase permite saber qué comprobaciones llegaron a ejecutarse.

Los resultados de 142/142 y 93/93 respaldan los casos documentados, incluidos programas negativos. Su interpretación debe mantenerse dentro del alcance: el analizador comprueba tipos, pero no ejecuta el fuente ni demuestra corrección de todos los programas posibles. Como continuación, conviene contrastar las reglas con la práctica 1 y ampliar pruebas solo cuando se incorporen requisitos nuevos.

## Conclusiones personales: completar por cada integrante

Este apartado requiere experiencias reales del equipo. No se atribuyen aprendizajes ni dificultades a personas que no proporcionaron su reflexión. Repetir la ficha siguiente por cada integrante y sustituir los campos antes de entregar.

| Campo | Contenido que debe completar el integrante |
| --- | --- |
| Nombre y matrícula | [Escribir nombre y matrícula] |
| Aprendizaje principal | [Explicar qué comprendió sobre tipos, AST o pila semántica, con un ejemplo del proyecto.] |
| Dificultad y solución | [Describir un problema que enfrentó y cómo participó en resolverlo.] |
| Aportación personal | [Indicar la parte realizada, revisada o comprobada.] |
| Mejora propuesta | [Proponer una mejora concreta y justificarla.] |

Sugerencia de redacción: convertir estas respuestas en uno o dos párrafos propios. Una conclusión personal debe relacionar una experiencia concreta con lo aprendido; no basta con repetir el objetivo de la práctica.


# 14. Referencias y preparación de entrega

## Referencias bibliográficas y técnicas

[1] Código fuente y pruebas del proyecto compiler. Revisión local del 16 de septiembre de 2026. Archivos: AnalizadorLexicoV2.py; AnalizadorSintacticoV2.py; AnalizadorSemanticoV2.py; AnalizadorSemanticoV3.py y sus suites. Fuente primaria de la gramática, acciones y resultados descritos.

[2] Instituto Tecnológico de Cd. Guzmán, Departamento de Sistemas y Computación. Guzmán S., Marco Antonio. Rúbrica: A. Semántico. Archivo proporcionado: U1 RUBRICA SEMANTICO ALUMNOS.pdf, 2 páginas; entrega ordinaria indicada: 18 de septiembre de 2026.

[3] Python Software Foundation. re - Regular expression operations. Documentación oficial de Python. Consulta: 16 de septiembre de 2026. https://docs.python.org/3/library/re.html

[4] Python Software Foundation. json - JSON encoder and decoder. Documentación oficial de Python. Consulta: 16 de septiembre de 2026. https://docs.python.org/3/library/json.html

[5] Python Software Foundation. Data Structures, apartado Using Lists as Stacks. Tutorial oficial de Python. Consulta: 16 de septiembre de 2026. https://docs.python.org/3/tutorial/datastructures.html

[6] Equipo del proyecto. Documentación del analizador sintáctico. Documento de la práctica anterior proporcionado por el equipo: DocumentacionAnalizadorSintactico.pdf, 14 páginas, sin fecha indicada en el texto. Antecedentes de integración léxica, gramática, árboles e implementación en Python.

## Correspondencia con los contenidos solicitados

| Contenido | Ubicación en el reporte |
| --- | --- |
| Portada e índice | Páginas 1 y 2. Completar identificación. |
| Introducción, desarrollo e implementación | Secciones 1, 4 y 10. |
| Formato y gramática del lenguaje | Secciones 2 y 3. |
| Esquemas de traducción y acciones semánticas | Secciones 5, 6 y 7. |
| Árboles anotados y comprobaciones | Secciones 8, 9, 11 y 12. |
| Conclusiones y referencias | Secciones 13 y 14. Completar reflexión personal. |

## Antes de subir a Moodle

Completar materia, grupo, número de práctica, integrantes y matrículas; redactar una conclusión por integrante; verificar las exclusiones con el docente; revisar que el PDF corresponda al código entregado y usar el nombre y espacio de entrega indicados en Moodle. La fecha de elaboración no acredita una entrega en la plataforma.

Este reporte se entrega como documento local para revisión. No se ha realizado ninguna carga a Moodle.
