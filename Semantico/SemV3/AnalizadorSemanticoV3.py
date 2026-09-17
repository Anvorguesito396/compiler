"""Semántico V3 enlazado al léxico V2 y sintáctico V2; conserva la semántica V2."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

# Si el paquete no está definido, añade la ruta padre al path para importaciones relativas
if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

# Importamos analizadores y utilidades de versiones anteriores
from Lexico.AnalizadorLexicoV2 import analizar_lexico, diagnostico, tabla_lexica
from Sintactico.AnalizadorSintacticoV2 import AnalizadorSintactico
from Semantico.SemV2.AnalizadorSemanticoV2 import (
    AnalizadorSemantico as BaseSemantica,
)

class AnalizadorSemantico(BaseSemantica):
    """Reutiliza verificaciones y pila de V2; añade ubicaciones exactas de V2."""
    
    # Redefine el manejo de variables para extraer la ubicación correcta del nodo
    def variable(self, nombre, nodo, padre=None, contexto='uso'):
        if isinstance(nodo, dict):
            # Obtiene la ubicación exacta si existe en la variable o el valor
            nodo = nodo.get('ubicacion_variable') or nodo.get('ubicacion_valor') or nodo
        return super().variable(nombre, nodo, padre, contexto)

    # Comprueba compatibilidad en asignaciones utilizando la ubicación del valor asignado
    def comparar_asignacion(self, nodo, nombre, destino, origen, padre=None):
        if isinstance(nodo, dict):
            nodo = nodo.get('ubicacion_valor') or nodo
        super().comparar_asignacion(nodo, nombre, destino, origen, padre)

    # Evalúa expresiones (operaciones aritméticas, lógicas, condicionales)
    def _evaluar(self, nodo, padre=None):
        # Si no es un operador, delega al padre
        if not isinstance(nodo, dict) or nodo.get('tipo') not in self.OPERADORES:
            return super()._evaluar(nodo, padre)
        
        pos = self.ubicacion(nodo, padre) # Ubicación de la operación actual
        tipo, hijos = nodo['tipo'], nodo.get('hijos')
        
        # Validación estructural del nodo: cantidad impar de hijos (operandos y operadores)
        valido = (isinstance(hijos, list) and bool(hijos) and len(hijos) % 2 == 1
                  and all(isinstance(h, dict) for h in hijos[::2])
                  and all(isinstance(h, str) and h in self.OPERADORES[tipo] for h in hijos[1::2])
                  and (tipo != 'condicion' or len(hijos) == 3))
        
        # Si el AST es inválido, retorna al comportamiento de V2
        if not valido:
            return super()._evaluar(nodo, padre)
        
        # Evalúa el primer hijo de la expresión
        self._evaluar(hijos[0], pos)
        posiciones = nodo.get('ubicaciones_operadores', [])
        
        # Itera sobre los pares operador-operando para evaluar de izquierda a derecha
        for i in range(1, len(hijos), 2):
            self._evaluar(hijos[i + 1], pos)
            derecha, izquierda = self.pop(), self.pop() # Recupera operandos de la pila
            op = hijos[i]
            reducido = 'error'
            
            if 'error' not in (izquierda, derecha):
                # Operaciones aritméticas requieren enteros
                if op in ('MAS', 'MENOS', 'MUL', 'DIV') and izquierda == derecha == 'ent':
                    reducido = 'ent'
                # Comparaciones relacionales requieren enteros y devuelven booleano
                elif op in ('MAYOR', 'MENOR') and izquierda == derecha == 'ent':
                    reducido = 'bool'
                # Comparación de igualdad permite tipos iguales y devuelve booleano
                elif op == 'IGUAL' and izquierda == derecha:
                    reducido = 'bool'
                else:
                    # Determinación de la ubicación exacta del error del operador
                    indice = (i - 1) // 2
                    ubicacion = posiciones[indice] if indice < len(posiciones) else nodo
                    
                    # Mensajes de error específicos según la operación
                    if op in ('MAS', 'MENOS', 'MUL', 'DIV'):
                        mensaje = 'Operación aritmética con tipos incompatibles (no enteros).'
                    else:
                        mensaje = f"Comparación con tipos incompatibles. No se puede aplicar '{op}' entre '{izquierda}' y '{derecha}'."
                    self.error(ubicacion, mensaje, pos)
            
            # Apila el tipo resultante de la operación parcial
            self.push(reducido)
            
        resultado = self.pop()
        nodo['tipo_inferido'] = resultado # Anota el árbol con el tipo inferido
        self.push(resultado)


def arbol_texto(ast):
    """Muestra los mismos nodos y tipos con las líneas de conexión de V1."""
    
    # Prepara el nodo para convertirlo en representación de texto y obtener sus hijos
    def preparar(nodo):
        if not isinstance(nodo, dict):
            return str(nodo), []
        etiqueta = nodo.get('tipo', 'declaracion')
        nombre = nodo.get('nombre', nodo.get('variable', nodo.get('valor', '')))
        tipo = f" [{nodo['tipo_inferido']}]" if 'tipo_inferido' in nodo else ''
        hijos = []
        for clave, valor in nodo.items():
            # Omitimos nodos de ubicación para mantener el árbol limpio
            if clave.startswith('ubicacion'):
                continue
            if isinstance(valor, (dict, list)):
                elementos = valor if isinstance(valor, list) else [valor]
                hijos.append((clave + ':', [preparar(h) for h in elementos]))
        return f'{etiqueta} {nombre}{tipo}', hijos

    lineas = []

    # Recorre recursivamente el árbol y genera el arte ASCII (las líneas)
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
    
    # 1. Fase Léxica
    tokens, errores = analizar_lexico(codigo)
    r = dict(exito=False, fase='léxico', errores=errores, ast=None,
             tokens=[asdict(t) for t in tokens], tabla_lexica=tabla_lexica(tokens),
             tabla_simbolos={}, traza_pila=[])
    if errores: return r # Si hay error léxico, detener aquí
    
    # 2. Fase Sintáctica
    parser = AnalizadorSintactico(tokens)
    ast = parser.parsear()
    r.update(fase='sintáctico', errores=parser.errores)
    if parser.errores: return r # Si hay error sintáctico, detener aquí
    
    # 3. Fase Semántica
    sem = AnalizadorSemantico()
    sem.analizar(ast)
    r.update(exito=not sem.errores, fase='semántico',
             errores=[dict(fase='semántico', **d) for d in sem.diagnosticos],
             ast=sem.ast, tabla_simbolos=sem.tabla_simbolos, traza_pila=sem.traza_pila)
    return r


def guardar_resultado(resultado, carpeta):
    """Sobrescribe todas las salidas propias incluso al fallar: no queda AST viejo."""
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    
    # Define los archivos JSON a guardar correspondientes a cada fase
    salidas = {'progfte.sem.v3.json': resultado,
               'progfte.ast.v2.json': resultado['ast'],
               'progfte.tok.v2.json': resultado['tokens'],
               'progfte.tab.v2.json': resultado['tabla_lexica']}
               
    for nombre, datos in salidas.items():
        (carpeta / nombre).write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding='utf-8')
        
    # Genera el árbol de texto si fue exitoso, si no genera la lista de errores
    if resultado['exito']:
        texto = arbol_texto(resultado['ast'])
    else:
        texto = '\n'.join(formatear_diagnostico(e) for e in resultado['errores'])
        
    # Guarda el texto del árbol o los errores en un archivo general
    (carpeta / 'progfte.sem.v3').write_text(texto + '\n', encoding='utf-8')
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
        
    # Asigna etiqueta legible a la fase del error
    etiqueta = {'semántico': 'Error semántico', 'sintáctico': 'Error sintáctico',
                'léxico': 'Error léxico', 'entrada': 'Error de entrada'}.get(fase, f'Error de {fase}')
    return f"{ubicacion}: {etiqueta}: {error['mensaje']}"


def main():
    # Permite imprimir las ramas también cuando Windows redirige la consola.
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
        
    # Configura los argumentos de línea de comandos
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--fuente', type=Path, default=Path(__file__).resolve().parents[2] / 'progfte.txt')
    cli.add_argument('--salida', type=Path, default=Path(__file__).parent / 'output')
    args = cli.parse_args()
    
    try:
        # Intenta leer y compilar el archivo fuente
        resultado = compilar(args.fuente.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError) as e:
        # Maneja errores de lectura del archivo de entrada
        resultado = dict(exito=False, fase='entrada', errores=[diagnostico('entrada', None, None, str(e))],
                         ast=None, tokens=[], tabla_lexica=[], tabla_simbolos={}, traza_pila=[])
                         
    # Guarda los resultados en archivos
    texto = guardar_resultado(resultado, args.salida)
    
    # Imprime resultados en consola
    if resultado['exito']:
        print('\n  ✓  Sin errores semánticos.\n')
        print('── Árbol Semántico Anotado ──\n')
        print(texto)
    else:
        fase = resultado['fase']
        print(f"\n  ✗  {len(resultado['errores'])} error(es) {fase}(s):\n")
        for linea in texto.splitlines():
            print(f'     • {linea}')
        print('\n  No se genera árbol semántico anotado debido a los errores.')
        
    # Devuelve el código de salida (0 si exito, 1 si error)
    return int(not resultado['exito'])


if __name__ == '__main__':
    raise SystemExit(main())
