@echo off
setlocal
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
echo =======================================================
echo Ejecutando Analizador Léxico, Sintáctico y Semántico...
echo =======================================================
python -X utf8 entrega\AnalizadorSemantico.py --fuente progfte.txt --salida entrega\output
if %errorlevel% neq 0 (
    echo.
    echo Error durante el analisis semantico. Proceso detenido.
    exit /b %errorlevel%
)

echo.
echo =======================================================
echo Generando Codigo Intermedio (Triplos Indirectos)...
echo =======================================================
python -X utf8 codigo3D\Codigo_triplos_indirectos.py --entrada entrega\output\progfte.ast.json --salida codigo3D\output
if %errorlevel% neq 0 (
    echo.
    echo Error al generar codigo intermedio.
    exit /b %errorlevel%
)

echo.
echo Proceso de compilacion completo.
