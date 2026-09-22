"""Analizador semántico de entrega, enlazado a los analizadores de esta carpeta."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

import copy
import re

# Agregar la carpeta 'entrega' al path para poder importar los analizadores base
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'entrega'))
from AnalizadorLexico import analizar_lexico, diagnostico, tabla_lexica
from AnalizadorSintactico import AnalizadorSintactico

# La clase base se incluye aquí para que entrega no dependa de otras versiones.
class BaseSemantica:
    TIPOS = {'ent', 'cad', 'bool'}
    OPERADORES = {'expresion': {'MAS', 'MENOS'}, 'termino': {'MUL', 'DIV'},
                  'condicion': {'IGUAL', 'MAYOR', 'MENOR'}}

    def __init__(self, ast_file=None):
        self.ast_file = ast_file
        self.ast = None
        self.tabla_simbolos = {}
        self.errores = []
        self.diagnosticos = []
        self.pila_semantica = []
        self.traza_pila = []
        self.memoria = {}

    @staticmethod
    def ubicacion(nodo, padre=None):
        # El AST original no contiene columnas: nunca se inventa una posición.
        nodo = nodo if isinstance(nodo, dict) else {}
        padre = padre or {}
        return {k: nodo[k] if isinstance(nodo.get(k), int) and nodo[k] > 0 else padre.get(k)
                for k in ('linea', 'columna')}

    def error(self, nodo, mensaje, padre=None):
        pos = self.ubicacion(nodo, padre)
        prefijo = f"Línea {pos['linea']}" if pos['linea'] else 'Ubicación no disponible'
        if pos['columna']:
            prefijo += f", columna {pos['columna']}"
        self.errores.append(f'{prefijo}: Error semántico: {mensaje}')
        self.diagnosticos.append(dict(**pos, mensaje=mensaje))

    def cargar_ast(self):
        self.ast = json.loads(Path(self.ast_file).read_text(encoding='utf-8-sig'))

    def analizar(self, ast=None):
        # Función principal para realizar el análisis semántico sobre el AST
        # Limpia las estructuras de datos de análisis anteriores
        self.errores.clear()
        self.diagnosticos.clear()
        self.tabla_simbolos.clear()
        self.pila_semantica.clear()
        self.traza_pila.clear()
        
        # Carga el árbol sintáctico (AST) desde parámetro o desde archivo
        if ast is not None:
            self.ast = copy.deepcopy(ast)
        elif self.ast_file is not None:
            self.cargar_ast()
            
        # Verifica que el AST cargado sea válido
        if not isinstance(self.ast, dict) or self.ast.get('tipo') != 'programa':
            self.error(self.ast, 'El árbol sintáctico del programa es inválido.')
            return self.errores
            
        # 1. Fase de recolección: registra todas las variables en la tabla de símbolos
        self.construir_tabla_simbolos()
        # 2. Fase de comprobación: verifica las sentencias y expresiones
        self.analizar_sentencias(self.ast.get('sentencias'), self.ubicacion(self.ast))
        
        # Retorna la lista de errores encontrados
        return self.errores

    def construir_tabla_simbolos(self):
        # Procesa la sección de declaraciones y llena la tabla de símbolos
        declaraciones = self.ast.get('declaraciones')
        if not isinstance(declaraciones, list):
            self.error(self.ast, 'La lista de declaraciones del árbol sintáctico es inválida.')
            return
            
        # Ámbito global como en el original. Primero registrar todos los nombres.
        for d in declaraciones:
            if not isinstance(d, dict) or not isinstance(d.get('nombre'), str) or d.get('tipo_dato') not in self.TIPOS:
                self.error(d, 'Se encontró una declaración inválida en el árbol sintáctico.')
                continue
                
            nombre = d['nombre']
            # Verifica que la variable no esté repetida
            if nombre in self.tabla_simbolos:
                self.error(d, f"Variable '{nombre}' declarada múltiple veces.")
            else:
                # Agrega la variable y su tipo a la tabla de símbolos
                self.tabla_simbolos[nombre] = d['tipo_dato']
            d['tipo_inferido'] = d['tipo_dato']
        for d in declaraciones:
            if not isinstance(d, dict) or d.get('tipo_dato') not in self.TIPOS:
                continue
            valor = d.get('valor')
            if valor is None:
                continue
            # El sintáctico guarda un lexema simple, no un árbol inicializador.
            if isinstance(valor, str) and re.fullmatch(r'\d+', valor):
                tipo = 'ent'
            elif isinstance(valor, str) and re.fullmatch(r'"[^"\r\n]*"', valor):
                tipo = 'cad'
            elif valor in ('verdadero', 'falso'):
                tipo = 'bool'
            elif isinstance(valor, str) and re.fullmatch(r'[a-zA-Z][a-zA-Z0-9]*', valor):
                tipo = self.variable(valor, d, contexto='inicializacion')
            else:
                self.error(d, 'El valor de inicialización es inválido.')
                tipo = 'error'
            d['tipo_inicializador'] = tipo
            self.comparar_asignacion(d, d.get('nombre'), d['tipo_dato'], tipo)

    def variable(self, nombre, nodo, padre=None, contexto='uso'):
        # Busca una variable en la tabla de símbolos y reporta error si no existe
        if isinstance(nombre, str) and nombre in self.tabla_simbolos:
            return self.tabla_simbolos[nombre] # Retorna el tipo de la variable
            
        # Si la variable no existe, genera un mensaje de error según el contexto (lectura, asignación, etc.)
        if contexto == 'lectura':
            mensaje = f"Variable '{nombre}' no declarada en lectura."
        elif contexto == 'asignacion':
            mensaje = f"Variable '{nombre}' no declarada."
        elif contexto == 'inicializacion':
            mensaje = f"Uso de variable '{nombre}' no declarada en inicialización."
        else:
            mensaje = f"Uso de variable '{nombre}' no declarada."
            
        self.error(nodo, mensaje, padre)
        return 'error'

    def comparar_asignacion(self, nodo, nombre, destino, origen, padre=None):
        # Verifica que los tipos coincidan al hacer una asignación (ej. no asignar un string a un entero)
        if 'error' not in (destino, origen) and destino != origen:
            self.error(nodo, f"Incompatibilidad de tipos en asignación a '{nombre}'. No se puede asignar '{origen}' a una variable de tipo '{destino}'.", padre)

    def analizar_sentencias(self, sentencias, padre=None):
        # Recorre la lista de sentencias para verificar la semántica de cada una
        if not isinstance(sentencias, list):
            self.error(None, 'La lista de sentencias del árbol sintáctico es inválida.', padre)
            return
        for s in sentencias:
            if not isinstance(s, dict):
                self.error(s, 'Se encontró una sentencia inválida en el árbol sintáctico.', padre)
                continue
            pos = self.ubicacion(s, padre)
            tipo = s.get('tipo')
            
            # Análisis según el tipo de sentencia
            if tipo == 'asignacion':
                # Verifica que la variable destino exista y evalúa la expresión a asignar
                destino = self.variable(s.get('variable'), s, pos, contexto='asignacion')
                origen, _ = self.evaluar_expresion(s.get('expresion'), pos)
                # Compara si el tipo de la expresión coincide con el tipo de la variable
                self.comparar_asignacion(s, s.get('variable'), destino, origen, pos)
                s['tipo_inferido'] = destino
            elif tipo == 'leer':
                # Verifica que la variable a leer exista
                s['tipo_inferido'] = self.variable(s.get('variable'), s, pos, contexto='lectura')
            elif tipo == 'imprimir':
                # Evalúa la expresión que se va a imprimir
                s['tipo_inferido'], _ = self.evaluar_expresion(s.get('expresion'), pos)
            elif tipo == 'si':
                # Evalúa la condición y verifica que sea de tipo booleano
                cond, _ = self.evaluar_expresion(s.get('condicion'), pos)
                if cond not in ('bool', 'error'):
                    self.error(s, f"La condición del 'si' debe ser booleana, se encontró '{cond}'.", pos)
                # Analiza recursivamente los bloques 'entonces' y 'sino'
                self.analizar_sentencias(s.get('entonces'), pos)
                self.analizar_sentencias(s.get('sino', []), pos)
            else:
                self.error(s, f"Tipo de sentencia desconocido en el árbol sintáctico: '{tipo}'.", pos)

    def push(self, tipo):
        self.pila_semantica.append(tipo)
        self.traza_pila.append(dict(accion='apilar', tipo=tipo, profundidad=len(self.pila_semantica)))

    def pop(self):
        tipo = self.pila_semantica.pop()
        self.traza_pila.append(dict(accion='desapilar', tipo=tipo, profundidad=len(self.pila_semantica)))
        return tipo

    def evaluar_expresion(self, nodo, padre=None):
        self._evaluar(nodo, padre)
        return self.pop(), self.ubicacion(nodo, padre)['linea']

    def _evaluar(self, nodo, padre=None):
        """Posorden sobre expresion/termino/factor/hijos del AST original."""
        pos = self.ubicacion(nodo, padre)
        resultado = 'error'
        if not isinstance(nodo, dict):
            self.error(nodo, 'La expresión está ausente o tiene una estructura inválida.', pos)
        else:
            tipo = nodo.get('tipo')
            if tipo in ('numero', 'cadena', 'bool'):
                resultado = {'numero': 'ent', 'cadena': 'cad', 'bool': 'bool'}[tipo]
            elif tipo == 'id':
                resultado = self.variable(nodo.get('nombre'), nodo, pos, contexto='uso')
            elif tipo == 'factor':
                self._evaluar(nodo.get('hijo'), pos)
                resultado = self.pop()
            elif tipo in self.OPERADORES:
                hijos = nodo.get('hijos')
                valido = (isinstance(hijos, list) and len(hijos) > 0 and len(hijos) % 2 == 1
                          and all(isinstance(h, dict) for h in hijos[::2])
                          and all(isinstance(h, str) and h in self.OPERADORES[tipo] for h in hijos[1::2])
                          and (tipo != 'condicion' or len(hijos) == 3))
                if not valido:
                    self.error(nodo, f"La estructura del nodo de tipo '{tipo}' es inválida.", pos)
                else:
                    self._evaluar(hijos[0], pos)
                    for i in range(1, len(hijos), 2):
                        self._evaluar(hijos[i + 1], pos)
                        derecha, izquierda = self.pop(), self.pop()
                        op = hijos[i]
                        reducido = 'error'
                        if 'error' not in (izquierda, derecha):
                            if op in ('MAS', 'MENOS', 'MUL', 'DIV') and izquierda == derecha == 'ent':
                                reducido = 'ent'
                            elif op in ('MAYOR', 'MENOR') and izquierda == derecha == 'ent':
                                reducido = 'bool'
                            elif op == 'IGUAL' and izquierda == derecha:
                                reducido = 'bool'
                            else:
                                if op in ('MAS', 'MENOS', 'MUL', 'DIV'):
                                    mensaje = 'Operación aritmética con tipos incompatibles (no enteros).'
                                else:
                                    mensaje = f"Comparación con tipos incompatibles. No se puede aplicar '{op}' entre '{izquierda}' y '{derecha}'."
                                self.error(nodo, mensaje, pos)
                        self.push(reducido)
                    resultado = self.pop()
            else:
                self.error(nodo, f"Tipo de expresión desconocido en el árbol sintáctico: '{tipo}'.", pos)
            nodo['tipo_inferido'] = resultado
        self.push(resultado)

    def guardar_arbol_anotado(self, output_file):
        Path(output_file).write_text(json.dumps(self.ast, ensure_ascii=False, indent=2), encoding='utf-8')

    def ejecutar(self):
        """Ejecuta el programa interpretando el AST."""
        if not self.ast or self.ast.get('tipo') != 'programa':
            return
        
        self.memoria.clear()
        
        # Inicializar variables según tabla de símbolos
        declaraciones = self.ast.get('declaraciones', [])
        for d in declaraciones:
            nombre = d.get('nombre')
            tipo_dato = d.get('tipo_dato')
            valor = d.get('valor')
            
            if valor is not None:
                if tipo_dato == 'ent':
                    self.memoria[nombre] = int(valor) if isinstance(valor, str) and re.fullmatch(r'\d+', valor) else self.memoria.get(valor, 0)
                elif tipo_dato == 'cad':
                    self.memoria[nombre] = str(valor).strip('"')
                elif tipo_dato == 'bool':
                    self.memoria[nombre] = True if valor == 'verdadero' else False
            else:
                # Valores por defecto
                if tipo_dato == 'ent':
                    self.memoria[nombre] = 0
                elif tipo_dato == 'cad':
                    self.memoria[nombre] = ""
                elif tipo_dato == 'bool':
                    self.memoria[nombre] = False

        self.ejecutar_sentencias(self.ast.get('sentencias', []))

    def ejecutar_sentencias(self, sentencias):
        for s in sentencias:
            tipo = s.get('tipo')
            if tipo == 'asignacion':
                var = s.get('variable')
                val = self.evaluar_valor(s.get('expresion'))
                self.memoria[var] = val
            elif tipo == 'leer':
                var = s.get('variable')
                tipo_dato = self.tabla_simbolos.get(var)
                while True:
                    try:
                        entrada = input(f"{var} ({tipo_dato}) > ")
                        if tipo_dato == 'ent':
                            val = int(entrada)
                        elif tipo_dato == 'bool':
                            if entrada.lower() in ('verdadero', 'true', '1'):
                                val = True
                            elif entrada.lower() in ('falso', 'false', '0'):
                                val = False
                            else:
                                raise ValueError("Valor booleano inválido")
                        elif tipo_dato == 'cad':
                            val = str(entrada)
                        else:
                            val = entrada
                        self.memoria[var] = val
                        break
                    except ValueError:
                        print(f"Error: Se esperaba una entrada de tipo {tipo_dato}. Intente de nuevo.")
            elif tipo == 'imprimir':
                val = self.evaluar_valor(s.get('expresion'))
                if val is True:
                    print("verdadero")
                elif val is False:
                    print("falso")
                else:
                    print(val)
            elif tipo == 'si':
                cond = self.evaluar_valor(s.get('condicion'))
                if cond:
                    self.ejecutar_sentencias(s.get('entonces', []))
                else:
                    self.ejecutar_sentencias(s.get('sino', []))

    def evaluar_valor(self, nodo):
        tipo = nodo.get('tipo')
        if tipo == 'numero':
            return int(nodo.get('valor'))
        elif tipo == 'cadena':
            return str(nodo.get('valor')).strip('"')
        elif tipo == 'bool':
            return True if nodo.get('valor') == 'verdadero' else False
        elif tipo == 'id':
            return self.memoria.get(nodo.get('nombre'))
        elif tipo == 'factor':
            return self.evaluar_valor(nodo.get('hijo'))
        elif tipo in self.OPERADORES:
            hijos = nodo.get('hijos')
            val = self.evaluar_valor(hijos[0])
            for i in range(1, len(hijos), 2):
                op = hijos[i]
                next_val = self.evaluar_valor(hijos[i+1])
                
                if op == 'MAS': val += next_val
                elif op == 'MENOS': val -= next_val
                elif op == 'MUL': val *= next_val
                elif op == 'DIV': 
                    if next_val == 0:
                        pos = self.ubicacion(nodo, padre=None)
                        prefijo = f"Línea {pos['linea']}" if pos['linea'] else 'Ubicación no disponible'
                        if pos['columna']:
                            prefijo += f", columna {pos['columna']} --"
                        print("--Error: No se puede dividir entre cero. "+prefijo)
                        sys.exit(1)
                    val //= next_val
                elif op == 'MAYOR': val = val > next_val
                elif op == 'MENOR': val = val < next_val
                elif op == 'IGUAL': val = val == next_val
            return val
        return None

class AnalizadorSemantico(BaseSemantica):
    """Reutiliza verificaciones y pila de V2; añade ubicaciones exactas de V2."""
    def variable(self, nombre, nodo, padre=None, contexto='uso'):
        if isinstance(nodo, dict):
            nodo = nodo.get('ubicacion_variable') or nodo.get('ubicacion_valor') or nodo
        return super().variable(nombre, nodo, padre, contexto)

    def comparar_asignacion(self, nodo, nombre, destino, origen, padre=None):
        if isinstance(nodo, dict):
            nodo = nodo.get('ubicacion_valor') or nodo
        super().comparar_asignacion(nodo, nombre, destino, origen, padre)

    def _evaluar(self, nodo, padre=None):
        if not isinstance(nodo, dict) or nodo.get('tipo') not in self.OPERADORES:
            return super()._evaluar(nodo, padre)
        pos = self.ubicacion(nodo, padre)
        tipo, hijos = nodo['tipo'], nodo.get('hijos')
        valido = (isinstance(hijos, list) and bool(hijos) and len(hijos) % 2 == 1
                  and all(isinstance(h, dict) for h in hijos[::2])
                  and all(isinstance(h, str) and h in self.OPERADORES[tipo] for h in hijos[1::2])
                  and (tipo != 'condicion' or len(hijos) == 3))
        if not valido:
            # Conserva el diagnóstico de AST inválido de V2.
            return super()._evaluar(nodo, padre)
        self._evaluar(hijos[0], pos)
        posiciones = nodo.get('ubicaciones_operadores', [])
        for i in range(1, len(hijos), 2):
            self._evaluar(hijos[i + 1], pos)
            derecha, izquierda = self.pop(), self.pop()
            op = hijos[i]
            reducido = 'error'
            if 'error' not in (izquierda, derecha):
                if op in ('MAS', 'MENOS', 'MUL', 'DIV') and izquierda == derecha == 'ent':
                    reducido = 'ent'
                elif op in ('MAYOR', 'MENOR') and izquierda == derecha == 'ent':
                    reducido = 'bool'
                elif op == 'IGUAL' and izquierda == derecha:
                    reducido = 'bool'
                else:
                    indice = (i - 1) // 2
                    ubicacion = posiciones[indice] if indice < len(posiciones) else nodo
                    if op in ('MAS', 'MENOS', 'MUL', 'DIV'):
                        mensaje = 'Operación aritmética con tipos incompatibles (no enteros).'
                    else:
                        mensaje = f"Comparación con tipos incompatibles. No se puede aplicar '{op}' entre '{izquierda}' y '{derecha}'."
                    self.error(ubicacion, mensaje, pos)
            self.push(reducido)
        resultado = self.pop()
        nodo['tipo_inferido'] = resultado
        self.push(resultado)


def arbol_texto(ast):
    """Muestra los mismos nodos y tipos con las líneas de conexión de V1."""
    def preparar(nodo):
        if not isinstance(nodo, dict):
            return str(nodo), []
        etiqueta = nodo.get('tipo', 'declaracion')
        nombre = nodo.get('nombre', nodo.get('variable', nodo.get('valor', '')))
        tipo = f" [{nodo['tipo_inferido']}]" if 'tipo_inferido' in nodo else ''
        hijos = []
        for clave, valor in nodo.items():
            # Las ubicaciones siguen en el JSON; no se dibujan como nodos.
            if clave.startswith('ubicacion'):
                continue
            if isinstance(valor, (dict, list)):
                elementos = valor if isinstance(valor, list) else [valor]
                hijos.append((clave + ':', [preparar(h) for h in elementos]))
        return f'{etiqueta} {nombre}{tipo}', hijos

    lineas = []

    def dibujar(rama, prefijo='', ultimo=True, raiz=False):
        etiqueta, hijos = rama
        conector = '' if raiz else ('└── ' if ultimo else '├── ')
        lineas.append(prefijo + conector + etiqueta)
        siguiente = '' if raiz else prefijo + ('    ' if ultimo else '│   ')
        for i, hijo in enumerate(hijos):
            dibujar(hijo, siguiente, i == len(hijos) - 1)

    dibujar(preparar(ast), raiz=True)
    return '\n'.join(lineas)


def compilar(codigo):
    """Una llamada; cada fase recibe solo el resultado válido de la anterior."""
    tokens, errores = analizar_lexico(codigo)
    r = dict(exito=False, fase='léxico', errores=errores, ast=None,
             tokens=[asdict(t) for t in tokens], tabla_lexica=tabla_lexica(tokens),
             tabla_simbolos={}, traza_pila=[], semantico_obj=None)
    if errores:
        return r
    parser = AnalizadorSintactico(tokens)
    ast = parser.parsear()
    r.update(fase='sintáctico', errores=parser.errores)
    if parser.errores:
        return r
    sem = AnalizadorSemantico()
    sem.analizar(ast)
    r.update(exito=not sem.errores, fase='semántico',
             errores=[dict(fase='semántico', **d) for d in sem.diagnosticos],
             ast=sem.ast, tabla_simbolos=sem.tabla_simbolos, traza_pila=sem.traza_pila,
             semantico_obj=sem)
    return r


def guardar_resultado(resultado, carpeta):
    """Sobrescribe todas las salidas propias incluso al fallar: no queda AST viejo."""
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    salidas = {'progfte.sem.json': {k:v for k,v in resultado.items() if k != 'semantico_obj'},
               'progfte.ast.json': resultado['ast'],
               'progfte.tok.json': resultado['tokens'],
               'progfte.tab.json': resultado['tabla_lexica']}
    for nombre, datos in salidas.items():
        (carpeta / nombre).write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding='utf-8')
    if resultado['exito']:
        texto = arbol_texto(resultado['ast'])
    else:
        texto = '\n'.join(formatear_diagnostico(e) for e in resultado['errores'])
    (carpeta / 'progfte.sem').write_text(texto + '\n', encoding='utf-8')
    return texto


def formatear_diagnostico(error):
    """Presenta los errores con el estilo de V1 y conserva la columna de V3."""
    linea, columna, fase = error.get('linea'), error.get('columna'), error.get('fase')
    if linea is not None:
        ubicacion = f'Línea {linea}'
        if columna is not None:
            ubicacion += f', columna {columna}'
    else:
        ubicacion = 'Ubicación no disponible'
    etiqueta = {'semántico': 'Error semántico', 'sintáctico': 'Error sintáctico',
                'léxico': 'Error léxico', 'entrada': 'Error de entrada'}.get(fase, f'Error de {fase}')
    return f"{ubicacion}: {etiqueta}: {error['mensaje']}"


def main():
    # Permite imprimir las ramas también cuando Windows redirige la consola.
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--fuente', type=Path, default=Path('progfte.txt'))
    cli.add_argument('--salida', type=Path, default=Path(__file__).parent / 'output')
    args = cli.parse_args()
    if not args.fuente.is_absolute():
        args.fuente = Path(__file__).resolve().parent.parent / args.fuente
    try:
        resultado = compilar(args.fuente.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError) as e:
        resultado = dict(exito=False, fase='entrada', errores=[diagnostico('entrada', None, None, str(e))],
                         ast=None, tokens=[], tabla_lexica=[], tabla_simbolos={}, traza_pila=[], semantico_obj=None)
    if resultado['exito']:
        if resultado.get('semantico_obj'):
                    resultado['semantico_obj'].ejecutar()
                    print('\n  ✓  Ejecución finalizada.\n')
        texto = guardar_resultado(resultado, args.salida)
        print('\n  ✓  Sin errores semánticos.\n')
        print('── Árbol Semántico Anotado ──\n')
        print(texto)
        print('\n── Ejecución del Programa ──\n')
    else:
        fase = resultado['fase']
        print(f"\n  ✗  {len(resultado['errores'])} error(es) {fase}(s):\n")
        for linea in texto.splitlines():
            print(f'     • {linea}')
        print('\n  No se genera árbol semántico anotado debido a los errores.')
    return int(not resultado['exito'])


if __name__ == '__main__':
    raise SystemExit(main())
