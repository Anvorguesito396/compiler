@echo off
setlocal
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

set "FUENTE=progfte.txt"
if not "%~1"=="" (
    if /I "%~1"=="--fuente" (
        if not "%~2"=="" set "FUENTE=%~2"
    ) else (
        set "FUENTE=%~1"
    )
)

echo =======================================================
echo [1/4] Ejecutando AnalizadorSemantico.py...
echo =======================================================
python -X utf8 -B "%~dp0entrega\AnalizadorSemantico.py" --fuente "%FUENTE%" --salida "%~dp0entrega\output"
set "RESULTADO=%errorlevel%"
if not "%RESULTADO%"=="0" (
    echo.
    echo [ERROR] Fallo en AnalizadorSemantico.py. Proceso detenido.
    exit /b %RESULTADO%
)

echo.
echo =======================================================
echo [2/4] Ejecutando Codigo_triplos_indirectos.py...
echo =======================================================
python -X utf8 -B "%~dp0codigo3D\Codigo_triplos_indirectos.py" --entrada "%~dp0entrega\output\progfte.ast.json" --salida "%~dp0codigo3D\output"
set "RESULTADO=%errorlevel%"
if not "%RESULTADO%"=="0" (
    echo.
    echo [ERROR] Fallo en Codigo_triplos_indirectos.py. Proceso detenido.
    exit /b %RESULTADO%
)

echo.
echo =======================================================
echo [3/4] Ejecutando CompilarOptimizado.py...
echo =======================================================
python -X utf8 -B "%~dp0optimizador\CompilarOptimizado.py" --fuente "%FUENTE%" --intermedio "%~dp0codigo3D\output_v2" --salida "%~dp0optimizador\output"
set "RESULTADO=%errorlevel%"
if not "%RESULTADO%"=="0" (
    echo.
    echo [ERROR] Fallo en CompilarOptimizado.py. Proceso detenido.
    exit /b %RESULTADO%
)

echo.
echo =======================================================
echo [4/4] Ejecutando CompilarObjeto_v2.py...
echo =======================================================
python -X utf8 -B "%~dp0Codigo_Objeto\CompilarObjeto_v2.py" --fuente "%FUENTE%" --intermedio "%~dp0codigo3D\output_v2" --optimizado "%~dp0optimizador\output" --salida "%~dp0Codigo_Objeto\output_v2"
set "RESULTADO=%errorlevel%"
if not "%RESULTADO%"=="0" (
    echo.
    echo [ERROR] Fallo en CompilarObjeto_v2.py. Proceso detenido.
    exit /b %RESULTADO%
)

echo.
echo =======================================================
echo Compilacion completa finalizada con exito.
echo =======================================================
exit /b 0
