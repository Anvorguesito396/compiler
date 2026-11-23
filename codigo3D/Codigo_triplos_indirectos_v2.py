"""Cadena independiente V2: inicializaciones, menos unario y tres direcciones."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from entrega.AnalizadorLexico import analizar_lexico, tabla_lexica, diagnostico
from entrega.AnalizadorSintactico import AnalizadorSintactico as SintacticoBase
from entrega.AnalizadorSemantico import AnalizadorSemantico as SemanticoBase, arbol_texto
from codigo3D.Codigo_triplos_indirectos import GeneradorTriplosIndirectos as GeneradorBase


class AnalizadorSintacticoV2(SintacticoBase):
    def r_factor(self):
        # El menos unario tiene mayor precedencia que multiplicación y división.
        if self.actual.tipo == 'MENOS':
            operador = self.consumir('MENOS')
            hijo = self.nodo('unario', operador, operador='MENOS', hijo=self.r_factor())
            return self.nodo('factor', operador, hijo=hijo)
        return super().r_factor()


class AnalizadorSemanticoV2(SemanticoBase):
    def _evaluar(self, nodo, padre=None):
        if not isinstance(nodo, dict) or nodo.get('tipo') != 'unario':
            return super()._evaluar(nodo, padre)
        self._evaluar(nodo.get('hijo'), self.ubicacion(nodo, padre))
        tipo = self.pop()
        if nodo.get('operador') != 'MENOS':
            self.error(nodo, 'Operador unario desconocido.', padre)
            tipo = 'error'
        elif tipo not in ('ent', 'error'):
            self.error(nodo, 'El menos unario requiere un operando entero.', padre)
            tipo = 'error'
        nodo['tipo_inferido'] = tipo
        self.push(tipo)


def compilar(codigo):
    tokens, errores = analizar_lexico(codigo)
    resultado = dict(exito=False, fase='léxico', errores=errores, ast=None,
                     tokens=[asdict(t) for t in tokens], tabla_lexica=tabla_lexica(tokens),
                     tabla_simbolos={}, traza_pila=[])
    if errores:
        return resultado
    parser = AnalizadorSintacticoV2(tokens)
    ast = parser.parsear()
    resultado.update(fase='sintáctico', errores=parser.errores)
    if parser.errores:
        return resultado
    sem = AnalizadorSemanticoV2()
    sem.analizar(ast)
    resultado.update(exito=not sem.errores, fase='semántico', ast=sem.ast,
                     errores=[dict(fase='semántico', **d) for d in sem.diagnosticos],
                     tabla_simbolos=sem.tabla_simbolos, traza_pila=sem.traza_pila)
    return resultado


class GeneradorTriplosIndirectosV2(GeneradorBase):
    def generar(self, ast):
        self.triplos.clear()
        self.indirectos.clear()
        self.temporales = 0
        # Validar antes de traducir, también cuando se proporciona un AST externo.
        sem = AnalizadorSemanticoV2()
        sem.analizar(ast)
        if sem.errores:
            raise ValueError('; '.join(sem.errores))
        # Las inicializaciones se ejecutan en el orden escrito. No se inventan
        # valores para variables declaradas sin inicializador.
        for declaracion in ast['declaraciones']:
            if declaracion.get('valor') is not None:
                self.agregar_triplo('=', declaracion['valor'], declaracion['nombre'])
        self.procesar_sentencias(ast['sentencias'])
        return True

    def procesar_sentencias(self, sentencias):
        for sentencia in sentencias:
            tipo = sentencia.get('tipo')
            if tipo == 'asignacion':
                valor = self.procesar_expresion(sentencia.get('expresion'))
                self.agregar_triplo('=', valor, sentencia.get('variable'))
            elif tipo == 'leer':
                self.agregar_triplo('LEER', sentencia.get('variable'), '')
            elif tipo == 'imprimir':
                valor = self.procesar_expresion(sentencia.get('expresion'))
                self.agregar_triplo('IMPRIMIR', valor, '')
            elif tipo == 'si':
                condicion = self.procesar_expresion(sentencia.get('condicion'))
                salto_falso = self.agregar_triplo('JMPF', condicion, '?')
                self.procesar_sentencias(sentencia.get('entonces', []))
                sino = sentencia.get('sino', [])
                if sino:
                    salto_fin = self.agregar_triplo('JMP', '', '?')
                    self.triplos[salto_falso] = ('JMPF', condicion, len(self.triplos))
                    self.procesar_sentencias(sino)
                    self.triplos[salto_fin] = ('JMP', '', len(self.triplos))
                else:
                    self.triplos[salto_falso] = ('JMPF', condicion, len(self.triplos))

    def procesar_expresion(self, nodo):
        if not isinstance(nodo, dict):
            return str(nodo)
        tipo = nodo.get('tipo')
        if isinstance(nodo, dict) and nodo.get('tipo') == 'unario':
            valor = self.procesar_expresion(nodo['hijo'])
            indice = self.agregar_triplo('NEG', valor, '')
            return f'[{indice}]'
        if tipo in ('numero', 'cadena', 'bool'):
            return str(nodo.get('valor'))
        if tipo == 'id':
            return str(nodo.get('nombre'))
        if tipo == 'factor':
            return self.procesar_expresion(nodo.get('hijo'))
        if tipo in ('expresion', 'termino', 'condicion'):
            hijos = nodo.get('hijos', [])
            if not hijos:
                return ''
            resultado = self.procesar_expresion(hijos[0])
            for i in range(1, len(hijos), 2):
                derecho = self.procesar_expresion(hijos[i + 1])
                indice = self.agregar_triplo(hijos[i], resultado, derecho)
                resultado = f'[{indice}]'
            return resultado
        return ''

    def codigo_tres_direcciones(self):
        simbolos = dict(MAS='+', MENOS='-', MUL='*', DIV='/',
                        MAYOR='>', MENOR='<', IGUAL='==')
        destinos = {b for op, a, b in self.triplos if op in ('JMP', 'JMPF')}
        lineas = []
        reservados = set()
        for op, a, b in self.triplos:
            valores = [b, a] if op == '=' else [a] if op == 'LEER' else [a, b]
            reservados.update(valor for valor in valores
                              if isinstance(valor, str) and valor.isalnum() and valor[0].isalpha())
        temporales = {}
        for i, (op, a, b) in enumerate(self.triplos):
            if op in simbolos or op == 'NEG':
                base = f't{i}'
                nombre = base
                sufijo = 1
                while nombre in reservados:
                    nombre = f'{base}x{sufijo}'
                    sufijo += 1
                temporales[i] = nombre
                reservados.add(nombre)

        def operando(arg):
            if isinstance(arg, str) and arg.startswith('['):
                return temporales[int(arg[1:-1])]
            return str(arg)

        for i, (op, a, b) in enumerate(self.triplos):
            if i in destinos:
                lineas.append(f'L{i}:')
            if op in simbolos:
                texto = f'{temporales[i]} = {operando(a)} {simbolos[op]} {operando(b)}'
            elif op == 'NEG':
                texto = f'{temporales[i]} = -{operando(a)}'
            elif op == '=':
                texto = f'{b} = {operando(a)}'
            elif op == 'JMPF':
                texto = f'ifFalse {operando(a)} goto L{b}'
            elif op == 'JMP':
                texto = f'goto L{b}'
            elif op == 'LEER':
                texto = f'leer {a}'
            elif op == 'IMPRIMIR':
                texto = f'imprimir {operando(a)}'
            else:
                raise ValueError(f'Operación desconocida: {op}')
            lineas.append('    ' + texto)
        # Etiqueta de salida explícita, incluso si no contiene una instrucción.
        lineas.append(f'L{len(self.triplos)}:')
        lineas.append('    fin')
        return '\n'.join(lineas) + '\n'

    def guardar_resultado(self, carpeta_salida):
        carpeta = Path(carpeta_salida)
        carpeta.mkdir(parents=True, exist_ok=True)
        datos = dict(exito=True, fase='codigo_intermedio', tipo='triplos_indirectos',
                     convencion_asignacion='(=, origen, destino)',
                     indirectos=self.indirectos,
                     triplos=[dict(indice=i, op=op, arg1=a, arg2=b)
                              for i, (op, a, b) in enumerate(self.triplos)])
        texto = 'PTR\tOP\tARG1\tARG2\n' + ''.join(
            f'{i}\t{op}\t{a}\t{b}\n' for i, (op, a, b) in enumerate(self.triplos))
        escribir_json(carpeta/'triplos_indirectos.json', datos)
        (carpeta/'triplos_indirectos.txt').write_text(texto, encoding='utf-8')
        (carpeta/'codigo_tres_direcciones.txt').write_text(self.codigo_tres_direcciones(), encoding='utf-8')
        return texto


def escribir_json(ruta, datos):
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding='utf-8')


def invalidar_salida(carpeta, errores=None):
    carpeta.mkdir(parents=True, exist_ok=True)
    escribir_json(carpeta/'triplos_indirectos.json',
                  dict(exito=False, errores=errores or [], indirectos=[], triplos=[]))
    escribir_json(carpeta/'progfte.ast.json', None)
    escribir_json(carpeta/'analisis.json', dict(exito=False, errores=errores or []))
    for nombre in ('triplos_indirectos.txt', 'codigo_tres_direcciones.txt', 'arbol_anotado.txt'):
        (carpeta/nombre).write_text('Sin resultado válido de esta ejecución.\n', encoding='utf-8')


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    cli = argparse.ArgumentParser(description=__doc__)
    entrada = cli.add_mutually_exclusive_group()
    entrada.add_argument('--fuente', type=Path)
    entrada.add_argument('--entrada', type=Path, help='AST existente; su vigencia corresponde al usuario.')
    cli.add_argument('--salida', type=Path, default=Path(__file__).parent/'output_v2')
    args = cli.parse_args()
    salida = args.salida if args.salida.is_absolute() else RAIZ/args.salida
    resultado = None
    try:
        ruta = args.entrada or args.fuente or Path('progfte.txt')
        ruta = ruta if ruta.is_absolute() else RAIZ/ruta
        contenido = ruta.read_text(encoding='utf-8-sig')
        # Capturar el AST antes de invalidar permite reutilizar explícitamente
        # uno ubicado en la carpeta de salida sin destruir la entrada al leerla.
        invalidar_salida(salida)
        if args.entrada:
            ast = json.loads(contenido)
            sem = AnalizadorSemanticoV2()
            sem.analizar(ast)
            resultado = dict(exito=not sem.errores, fase='semántico', ast=sem.ast,
                             errores=sem.diagnosticos)
        else:
            resultado = compilar(contenido)
        if not resultado['exito']:
            invalidar_salida(salida, resultado['errores'])
            escribir_json(salida/'analisis.json', resultado)
            for error in resultado['errores']:
                print(error)
            return 1
        generador = GeneradorTriplosIndirectosV2()
        generador.generar(resultado['ast'])
        texto = generador.guardar_resultado(salida)
        escribir_json(salida/'analisis.json', resultado)
        escribir_json(salida/'progfte.ast.json', resultado['ast'])
        (salida/'arbol_anotado.txt').write_text(arbol_texto(resultado['ast'])+'\n', encoding='utf-8')
        print(texto)
        print('=== CÓDIGO DE TRES DIRECCIONES ===')
        print(generador.codigo_tres_direcciones())
        return 0
    except (OSError, UnicodeError, ValueError, TypeError, KeyError, IndexError, RecursionError) as error:
        invalidar_salida(salida, [str(error)])
        print(f'Error: {error}')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
