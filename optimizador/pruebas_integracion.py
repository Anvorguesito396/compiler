"""Verifica el batch desde otro directorio y la invalidación de productos."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

RAIZ=Path(__file__).resolve().parents[1]


def main():
    (RAIZ/'tmp').mkdir(exist_ok=True)
    pruebas=[]
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf-8')
    with tempfile.TemporaryDirectory(prefix='optimizador-',dir=RAIZ/'tmp') as tmp:
        carpeta=Path(tmp); fuente=carpeta/'fuente.txt'
        salida=carpeta/'salida'; intermedio=carpeta/'intermedio'
        for nombre,codigo,ok in [
            ('Batch desde otra carpeta','programa p declarar inicio imprimir(7+8/8); fin',True),
            ('Fallo léxico tras éxito','@',False),
            ('Nueva compilación válida','programa p declarar inicio imprimir(1); fin',True),
            ('Fallo sintáctico','programa p declarar inicio imprimir(); fin',False),
            ('Fallo semántico','programa p declarar ent x; inicio x="a"; fin',False),
            ('Fuente inexistente',None,False),
        ]:
            if codigo is None:
                fuente.unlink()
            else:
                fuente.write_text(codigo,encoding='utf-8')
            p=subprocess.run(['cmd.exe','/d','/c',str(RAIZ/'compilar_optimizado.bat'),
                              '--fuente',str(fuente),'--salida',str(salida),'--intermedio',str(intermedio)],
                             cwd=carpeta,env=env,capture_output=True,timeout=20)
            informe=json.loads((salida/'optimizacion.json').read_text(encoding='utf-8'))
            triples=json.loads((salida/'triplos_optimizados.json').read_text(encoding='utf-8'))
            cumple=(p.returncode==0)==ok and informe['exito']==ok and triples['exito']==ok
            if not ok:
                cumple &= 'imprimir' not in (salida/'codigo_optimizado.txt').read_text(encoding='utf-8')
            pruebas.append(dict(prueba=nombre,cumple=bool(cumple),retorno=p.returncode))
        for nombre,datos in [('JSON inválido','{'),('Esquema inválido','[]'),
                             ('Ciclo no admitido',json.dumps(dict(exito=True,indirectos=[0],
                                 triplos=[dict(indice=0,op='JMP',arg1='',arg2=0)])))]:
            entrada=carpeta/'entrada.json';entrada.write_text(datos,encoding='utf-8')
            p=subprocess.run([sys.executable,'-B',str(RAIZ/'optimizador/Optimizador.py'),
                              '--entrada',str(entrada),'--salida',str(salida)],
                             cwd=carpeta,env=env,capture_output=True,timeout=20)
            r=json.loads((salida/'optimizacion.json').read_text(encoding='utf-8'))
            pruebas.append(dict(prueba=nombre,cumple=p.returncode!=0 and not r['exito']))
    r=dict(total=len(pruebas),aprobadas=sum(t['cumple'] for t in pruebas),pruebas=pruebas)
    (Path(__file__).parent/'resultados_integracion.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f"{r['aprobadas']}/{r['total']}")
    return int(r['aprobadas']!=r['total'])


if __name__=='__main__':
    raise SystemExit(main())
