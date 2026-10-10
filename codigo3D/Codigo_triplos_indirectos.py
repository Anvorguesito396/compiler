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
        return True

    def procesar_sentencias(self, sentencias):
        for s in sentencias:
            tipo = s.get('tipo')
            if tipo == 'asignacion':
                valor = self.procesar_expresion(s.get('expresion'))
                self.agregar_triplo('=', valor, s.get('variable'))
            elif tipo == 'leer':
                self.agregar_triplo('LEER', s.get('variable'), '')
            elif tipo == 'imprimir':
                valor = self.procesar_expresion(s.get('expresion'))
                self.agregar_triplo('IMPRIMIR', valor, '')
            elif tipo == 'si':
                cond = self.procesar_expresion(s.get('condicion'))
                # Salto si la condición es falsa
                ind_salto_falso = self.agregar_triplo('JMPF', cond, '?')
                
                self.procesar_sentencias(s.get('entonces', []))
                
                sino = s.get('sino', [])
                if sino:
                    ind_salto_fin = self.agregar_triplo('JMP', '', '?')
                    # Completar el salto falso para ir al sino
                    self.triplos[ind_salto_falso] = ('JMPF', cond, len(self.triplos))
                    self.procesar_sentencias(sino)
                    # Completar el salto del final del entonces
                    self.triplos[ind_salto_fin] = ('JMP', '', len(self.triplos))
                else:
                    # Completar el salto falso para ir al final
                    self.triplos[ind_salto_falso] = ('JMPF', cond, len(self.triplos))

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
        elif tipo in ('expresion', 'termino', 'condicion'):
            hijos = nodo.get('hijos', [])
            if not hijos:
                return ""
            
            resultado_actual = self.procesar_expresion(hijos[0])
            for i in range(1, len(hijos), 2):
                op = hijos[i]
                der = self.procesar_expresion(hijos[i + 1])
                ind = self.agregar_triplo(op, resultado_actual, der)
                resultado_actual = f"[{ind}]"
            return resultado_actual
            
        return ""

    def guardar_resultado(self, carpeta_salida):
        # Crear la carpeta de salida si no existe
        ruta_salida = Path(carpeta_salida)
        ruta_salida.mkdir(parents=True, exist_ok=True)
        
        texto = "=== TRIPLOS INDIRECTOS ===\n"
        texto += "PTR\tOP\tARG1\tARG2\n"
        
        datos_json = {
            "fase": "codigo_intermedio",
            "tipo": "triplos_indirectos",
            "indirectos": self.indirectos,
            "triplos": []
        }
        
        for i, puntero in enumerate(self.indirectos):
            op, arg1, arg2 = self.triplos[puntero]
            texto += f"{i}\t{op}\t{arg1}\t{arg2}\n"
            datos_json["triplos"].append({
                "indice": i,
                "op": op,
                "arg1": arg1,
                "arg2": arg2
            })
            
        (ruta_salida / 'triplos_indirectos.txt').write_text(texto, encoding='utf-8')
        (ruta_salida / 'triplos_indirectos.json').write_text(json.dumps(datos_json, indent=2, ensure_ascii=False), encoding='utf-8')
        
        return texto

def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
        
    cli = argparse.ArgumentParser(description="Generador de Código Intermedio (Triplos Indirectos)")
    cli.add_argument('--entrada', type=Path, default=Path('../entrega/output/progfte.ast.json'), help="Archivo AST de entrada")
    cli.add_argument('--salida', type=Path, default=Path('output'), help="Carpeta de salida")
    args = cli.parse_args()
    
    if not args.entrada.is_absolute():
        # Resolvemos asumiendo que si comienza con '..', es relativa al script.
        # Si no, asumimos que es relativa al directorio actual desde el cual se llama (CWD).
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
