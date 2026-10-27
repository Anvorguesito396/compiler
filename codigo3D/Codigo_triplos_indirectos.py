import argparse
import json
from pathlib import Path
import sys

class GeneradorTriplosIndirectos:
    def __init__(self):
        self.triplos = []
        self.indirectos = []
        self.temporales = 0
        
    def nuevo_temporal(self):
        self.temporales += 1
        return f"T{self.temporales}"
        
    def agregar_triplo(self, op, arg1, arg2):
        indice_triplo = len(self.triplos)
        self.triplos.append((op, arg1, arg2))
        self.indirectos.append(indice_triplo)
        return indice_triplo

    def generar(self, ast):
        self.triplos.clear()
        self.indirectos.clear()
        self.temporales = 0
        
        if not isinstance(ast, dict) or ast.get('tipo') != 'programa':
            return False
            
        sentencias = ast.get('sentencias', [])
        self.procesar_sentencias(sentencias)
        # Triplo de terminación: garantiza que los saltos hacia el "final"
        # del programa (JMP/JMPF del último 'si') apunten a un triplo existente.
        self.agregar_triplo('FIN', '', '')
        return True

    def procesar_sentencias(self, sentencias):
        for s in sentencias:
            tipo = s.get('tipo')
            if tipo == 'asignacion':
                valor = self.procesar_expresion(s.get('expresion'))
                # Se ajusta el orden para Triplos: op(=), arg1(variable destino), arg2(referencia del valor)
                self.agregar_triplo('=', s.get('variable'), valor)
            elif tipo == 'leer':
                self.agregar_triplo('LEER', s.get('variable'), '')
            elif tipo == 'imprimir':
                valor = self.procesar_expresion(s.get('expresion'))
                self.agregar_triplo('IMPRIMIR', valor, '')
            elif tipo == 'si':
                cond = self.procesar_expresion(s.get('condicion'))
                # Salto condicional si la condición es falsa
                ind_salto_falso = self.agregar_triplo('JMPF', cond, '?')
                
                self.procesar_sentencias(s.get('entonces', []))
                
                sino = s.get('sino', [])
                if sino:
                    # Salto incondicional al final del 'entonces'
                    ind_salto_fin = self.agregar_triplo('JMP', '', '?')
                    # Completar el salto falso para ir al sino usando paréntesis para la referencia
                    self.triplos[ind_salto_falso] = ('JMPF', cond, f"({len(self.triplos)})")
                    self.procesar_sentencias(sino)
                    # Completar el salto del final del entonces
                    self.triplos[ind_salto_fin] = ('JMP', '', f"({len(self.triplos)})")
                else:
                    # Completar el salto falso para ir al final
                    self.triplos[ind_salto_falso] = ('JMPF', cond, f"({len(self.triplos)})")

    def procesar_expresion(self, nodo):
        if not isinstance(nodo, dict):
            return str(nodo)
            
        tipo = nodo.get('tipo')
        if tipo in ('numero', 'cadena', 'bool'):
            return str(nodo.get('valor'))
        elif tipo == 'id':
            return str(nodo.get('nombre'))
        elif tipo == 'factor':
            return self.procesar_expresion(nodo.get('hijo'))
        # Manejo específico de operaciones unarias (ej. negativo)
        elif tipo == 'unario':
            op_original = nodo.get('operador')
            # Traducir '-' unario a 'menos' según el documento de revisión
            op = 'menos' if op_original == '-' else op_original
            hijo = self.procesar_expresion(nodo.get('hijo'))
            ind = self.agregar_triplo(op, hijo, '')
            return f"({ind})"
        elif tipo in ('expresion', 'termino', 'condicion'):
            hijos = nodo.get('hijos', [])
            if not hijos:
                return ""
            
            resultado_actual = self.procesar_expresion(hijos[0])
            for i in range(1, len(hijos), 2):
                op = hijos[i]
                der = self.procesar_expresion(hijos[i + 1])
                ind = self.agregar_triplo(op, resultado_actual, der)
                # Formato de referencia en triplos usando paréntesis ej: (0), (1)
                resultado_actual = f"({ind})"
            return resultado_actual
            
        return ""

    def guardar_resultado(self, carpeta_salida):
        # Crear la carpeta de salida si no existe
        ruta_salida = Path(carpeta_salida)
        ruta_salida.mkdir(parents=True, exist_ok=True)
        
        # Ajuste de encabezados con formato de columnas de ancho fijo
        texto = "=== TRIPLOS ===\n"
        # <15, <10, etc. indican alineación a la izquierda rellenando con espacios
        texto += f"{'instrucción':<15}{'op':<10}{'arg1':<15}{'arg2':<15}\n"
        texto += "-" * 55 + "\n"
        
        datos_json = {
            "fase": "codigo_intermedio",
            "tipo": "triplos",
            "indirectos": self.indirectos,
            "triplos": []
        }
        
        for i, puntero in enumerate(self.indirectos):
            op, arg1, arg2 = self.triplos[puntero]
            # Formato de índice con paréntesis para las instrucciones
            inst_str = f"({i})"
            op_str = str(op)
            arg1_str = str(arg1)
            arg2_str = str(arg2)
            
            texto += f"{inst_str:<15}{op_str:<10}{arg1_str:<15}{arg2_str:<15}\n"
            datos_json["triplos"].append({
                "indice": f"({i})",
                "op": op,
                "arg1": arg1,
                "arg2": arg2
            })
            
        (ruta_salida / 'triplos.txt').write_text(texto, encoding='utf-8')
        (ruta_salida / 'triplos.json').write_text(json.dumps(datos_json, indent=2, ensure_ascii=False), encoding='utf-8')
        
        return texto

def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
        
    cli = argparse.ArgumentParser(description="Generador de Código Intermedio (Triplos)")
    cli.add_argument('--entrada', type=Path, default=Path('../entrega/output/progfte.ast.json'), help="Archivo AST de entrada")
    cli.add_argument('--salida', type=Path, default=Path('output'), help="Carpeta de salida")
    args = cli.parse_args()
    
    if not args.entrada.is_absolute():
        if str(args.entrada).startswith('..'):
            args.entrada = Path(__file__).resolve().parent / args.entrada
        else:
            args.entrada = Path.cwd() / args.entrada
        
    if not args.entrada.exists():
        print(f"Error: No se encuentra el archivo de entrada {args.entrada}")
        return 1
        
    try:
        ast = json.loads(args.entrada.read_text(encoding='utf-8'))
        generador = GeneradorTriplosIndirectos()
        if generador.generar(ast):
            texto = generador.guardar_resultado(args.salida)
            print("✓ Generación de código intermedio exitosa.")
            print("\n" + texto)
            return 0
        else:
            print("Error: AST inválido.")
            return 1
    except Exception as e:
        print(f"Error al procesar: {e}")
        return 1

if __name__ == '__main__':
    sys.exit(main())