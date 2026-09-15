import json
import os
import subprocess

class AnalizadorSemantico:
    def __init__(self, ast_file):
        self.ast_file = ast_file
        self.ast = None
        self.tabla_simbolos = {}
        self.errores = []

    def cargar_ast(self):
        with open(self.ast_file, 'r', encoding='utf-8') as f:
            self.ast = json.load(f)

    def construir_tabla_simbolos(self):
        # Utiliza la sección de declaraciones del AST para llenar la tabla de símbolos
        if "declaraciones" in self.ast:
            for decl in self.ast["declaraciones"]:
                nombre = decl["nombre"]
                tipo = decl["tipo_dato"]
                linea = decl.get("linea", -1)
                l_str = f"Línea {linea}: " if linea > 0 else ""
                
                if nombre in self.tabla_simbolos:
                    self.errores.append(f"{l_str}Error semántico: Variable '{nombre}' declarada múltiple veces.")
                else:
                    self.tabla_simbolos[nombre] = tipo

    def analizar(self):
        self.cargar_ast()
        self.construir_tabla_simbolos()
        
        if "sentencias" in self.ast:
            self.analizar_sentencias(self.ast["sentencias"])

    def analizar_sentencias(self, sentencias):
        for sentencia in sentencias:
            tipo = sentencia.get("tipo")
            linea = sentencia.get("linea", -1)
            l_str = f"Línea {linea}: " if linea > 0 else ""

            if tipo == "asignacion":
                var_nombre = sentencia.get("variable")
                if var_nombre not in self.tabla_simbolos:
                    self.errores.append(f"{l_str}Error semántico: Variable '{var_nombre}' no declarada.")
                    var_tipo = "error"
                else:
                    var_tipo = self.tabla_simbolos[var_nombre]
                
                exp_tipo, exp_linea = self.evaluar_expresion(sentencia.get("expresion"), l_str)
                
                if var_tipo != "error" and exp_tipo != "error" and var_tipo != exp_tipo:
                    self.errores.append(f"{l_str}Error semántico: Incompatibilidad de tipos en asignación a '{var_nombre}'. No se puede asignar '{exp_tipo}' a una variable de tipo '{var_tipo}'.")
            
            elif tipo == "leer":
                var_nombre = sentencia.get("variable")
                if var_nombre not in self.tabla_simbolos:
                    self.errores.append(f"{l_str}Error semántico: Variable '{var_nombre}' no declarada en lectura.")
            
            elif tipo == "imprimir":
                self.evaluar_expresion(sentencia.get("expresion"), l_str)
                
            elif tipo == "condicion":
                cond_tipo, cond_linea = self.evaluar_expresion(sentencia.get("condicion"), l_str)
                if cond_tipo != "bool" and cond_tipo != "error":
                     self.errores.append(f"{l_str}Error semántico: La condición del 'si' debe ser booleana, se encontró '{cond_tipo}'.")
                
                if "sentencias_verdaderas" in sentencia:
                    self.analizar_sentencias(sentencia["sentencias_verdaderas"])
                if "sentencias_falsas" in sentencia:
                    self.analizar_sentencias(sentencia["sentencias_falsas"])

    def evaluar_expresion(self, nodo, parent_l_str=""):
        if not isinstance(nodo, dict):
            return "error", -1
        
        tipo_nodo = nodo.get("tipo")
        linea = nodo.get("linea", -1)
        l_str = f"Línea {linea}: " if linea > 0 else parent_l_str
        
        if tipo_nodo == "expresion" or tipo_nodo == "termino":
            tipos_hijos = []
            for hijo in nodo.get("hijos", []):
                if isinstance(hijo, dict):
                    t, _ = self.evaluar_expresion(hijo, l_str)
                    tipos_hijos.append(t)
            
            if len(tipos_hijos) == 1:
                tipo_inferido = tipos_hijos[0]
            else:
                if any(t != "ent" and t != "error" for t in tipos_hijos):
                    self.errores.append(f"{l_str}Error semántico: Operación aritmética con tipos incompatibles (no enteros).")
                    tipo_inferido = "error"
                elif "error" in tipos_hijos:
                    tipo_inferido = "error"
                else:
                    tipo_inferido = "ent"
                    
            nodo["tipo_inferido"] = tipo_inferido
            return tipo_inferido, linea
            
        elif tipo_nodo == "condicion_expr": 
            tipos_hijos = []
            for hijo in nodo.get("hijos", []):
                if isinstance(hijo, dict):
                    t, _ = self.evaluar_expresion(hijo, l_str)
                    tipos_hijos.append(t)
            tipo_inferido = "bool"
            nodo["tipo_inferido"] = tipo_inferido
            return tipo_inferido, linea

        elif tipo_nodo == "factor":
            hijo = nodo.get("hijo")
            if isinstance(hijo, dict):
                tipo_inferido, ln = self.evaluar_expresion(hijo, l_str)
                if linea == -1: linea = ln
            else:
                tipo_inferido = "error"
            nodo["tipo_inferido"] = tipo_inferido
            return tipo_inferido, linea
            
        elif tipo_nodo == "id":
            nombre = nodo.get("nombre")
            if nombre in self.tabla_simbolos:
                tipo_inferido = self.tabla_simbolos[nombre]
            else:
                self.errores.append(f"{l_str}Error semántico: Uso de variable '{nombre}' no declarada.")
                tipo_inferido = "error"
            nodo["tipo_inferido"] = tipo_inferido
            return tipo_inferido, linea
            
        elif tipo_nodo == "numero":
            nodo["tipo_inferido"] = "ent"
            return "ent", linea
            
        elif tipo_nodo == "cadena":
            nodo["tipo_inferido"] = "cad"
            return "cad", linea
            
        elif tipo_nodo == "bool":
            nodo["tipo_inferido"] = "bool"
            return "bool", linea
            
        return "error", linea

    def guardar_arbol_anotado(self, output_file):
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(self.ast, f, indent=4)

import io, sys

def aplanar_semantico(nodo):
    if isinstance(nodo, str):
        simbolo = {"MAS":"+","MENOS":"-","MUL":"*","DIV":"/",
                   "IGUAL":"==","MAYOR":">","MENOR":"<"}.get(nodo, nodo)
        return [{"texto": simbolo, "tipo": ""}]
    if not isinstance(nodo, dict):
        return [{"texto": str(nodo), "tipo": ""}]

    tipo = nodo.get("tipo","?")
    ti = nodo.get("tipo_inferido", "")
    t_str = f" [{ti}]" if ti else ""

    if tipo == "factor":
        return aplanar_semantico(nodo["hijo"])
    if tipo in ("expresion","termino", "condicion"):
        res = []
        for h in nodo["hijos"]: res += aplanar_semantico(h)
        return res
    if tipo == "numero": return [{"texto": nodo["valor"], "tipo": t_str}]
    if tipo == "id": return [{"texto": nodo["nombre"], "tipo": t_str}]
    if tipo == "bool": return [{"texto": nodo["valor"], "tipo": t_str}]
    if tipo == "cadena": return [{"texto": '"' + nodo["valor"] + '"', "tipo": t_str}]
    return []

def imprimir_arbol_semantico(nodo, prefix=None, is_last=True):
    BRANCH = "├── "; LAST = "└── "; PIPE = "│   "; SPACE = "    "
    is_root = prefix is None
    conn = "" if is_root else (LAST if is_last else BRANCH)
    cp   = "" if is_root else (prefix + (SPACE if is_last else PIPE))

    def linea(label): print((prefix or "") + conn + label)

    def imprimir_hojas(hojas, base):
        for i, h in enumerate(hojas):
            last = i == len(hojas) - 1
            print(base + (LAST if last else BRANCH) + h["texto"] + h["tipo"])

    def imprimir_sentencias(stmts, base):
        for i, s in enumerate(stmts):
            imprimir_arbol_semantico(s, base, i == len(stmts) - 1)

    if nodo is None: linea("None"); return
    tipo = nodo.get("tipo", "?")

    if tipo == "programa":
        linea(f"PROGRAMA  '{nodo['nombre']}'")
        decls = nodo.get("declaraciones", [])
        stmts = nodo.get("sentencias", [])
        c1 = BRANCH if stmts else LAST
        e1 = PIPE   if stmts else SPACE
        print(cp + c1 + "DECLARACIONES")
        for i, d in enumerate(decls):
            last = i == len(decls) - 1
            eti = f"var {d['nombre']} : {d['tipo_dato']}"
            if d.get("valor") is not None: eti += f" = {d['valor']}"
            print(cp + e1 + (LAST if last else BRANCH) + eti)
        print(cp + LAST + "SENTENCIAS")
        imprimir_sentencias(stmts, cp + SPACE)

    elif tipo == "asignacion":
        hojas = [{"texto": nodo["variable"], "tipo": f" [{nodo.get('tipo_inferido','')}]"}, {"texto": "=", "tipo": ""}] + aplanar_semantico(nodo["expresion"])
        linea("ASIG")
        imprimir_hojas(hojas, cp)

    elif tipo == "leer":
        linea("LEER")
        print(cp + LAST + nodo["variable"])

    elif tipo == "imprimir":
        linea("IMPRIMIR")
        imprimir_hojas(aplanar_semantico(nodo["expresion"]), cp)

    elif tipo == "condicion_si":
        linea("SI")
        print(cp + BRANCH + "CONDICION")
        imprimir_hojas(aplanar_semantico(nodo["condicion"]), cp + PIPE)
        sv = nodo.get("sentencias_verdaderas", [])
        sf = nodo.get("sentencias_falsas", [])
        c_sv = BRANCH if sf else LAST
        e_sv = PIPE if sf else SPACE
        print(cp + c_sv + "ENTONCES")
        imprimir_sentencias(sv, cp + e_sv)
        if sf:
            print(cp + LAST + "SINO")
            imprimir_sentencias(sf, cp + SPACE)


if __name__ == "__main__":
    _dir_actual = os.path.dirname(os.path.abspath(__file__))
    _raiz_proyecto = os.path.abspath(os.path.join(_dir_actual, "..", ".."))
    _output = os.path.join(_dir_actual, "output")
    os.makedirs(_output, exist_ok=True)
    
    # ── 1. Ejecutar el analizador sintáctico automáticamente ──
    print("── Ejecutando analizador sintáctico... ──")
    sintactico_path = os.path.join(_raiz_proyecto, "Sintactico", "analizadorSintactico(1).py")
    try:
        # Ejecutamos el analizador sintáctico. Se usará el ejecutable de python actual.
        import sys
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        subprocess.run([sys.executable, '-B', sintactico_path], cwd=_raiz_proyecto, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        print("  ✓ Analizador sintáctico ejecutado con éxito.\n")
    except subprocess.CalledProcessError as e:
        print("  [ADVERTENCIA] El analizador sintáctico terminó con errores. Revisa la salida del mismo.\n")
        
    ast_path = os.path.join(_raiz_proyecto, "progfte.ast.json")
    sem_path = os.path.join(_output, "progfte.sem")
    
    if not os.path.exists(ast_path):
        print(f"No se encontró el archivo AST: {ast_path}")
        exit(1)
        
    print(f"── Iniciando Análisis Semántico ──")
    analizador = AnalizadorSemantico(ast_path)
    analizador.analizar()
    
    analizador.guardar_arbol_anotado(sem_path)
    
    if analizador.errores:
        print(f"\n  ✗  {len(analizador.errores)} error(es) semántico(s):\n")
        for e in analizador.errores: print(f"     • {e}")
        
        with open(sem_path, "w", encoding="utf-8") as f:
            f.write("ERRORES SEMÁNTICOS\n" + "=" * 50 + "\n")
            for e in analizador.errores: f.write(f"• {e}\n")
        print("\n  No se genera árbol semántico anotado debido a los errores.")
        print(f"  Errores guardados  →  progfte.sem")
    else:
        print("\n  ✓  Sin errores semánticos.")
        
        buf = io.StringIO(); old = sys.stdout; sys.stdout = buf
        imprimir_arbol_semantico(analizador.ast)
        sys.stdout = old
        arbol_txt = buf.getvalue()

        with open(sem_path, "w", encoding="utf-8") as f:
            f.write("ÁRBOL SEMÁNTICO ANOTADO\n" + "=" * 50 + "\n")
            f.write(arbol_txt)
            
        print(f"\n── Árbol Semántico Anotado ──\n{arbol_txt}")
        print("  Árbol semántico anotado guardado  -> progfte.sem")
