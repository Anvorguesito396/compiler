@echo off
echo =======================================================
echo Ejecutando Analizador Léxico, Sintáctico y Semántico...
echo =======================================================
python entrega\AnalizadorSemantico.py --fuente progfte.txt --salida entrega\output
if %errorlevel% neq 0 (
    echo.
    echo Error durante el analisis semantico. Proceso detenido.
    exit /b %errorlevel%
)

echo.
echo =======================================================
echo Generando Codigo Intermedio (Triplos Indirectos)...
echo =======================================================
python codigo3D\Codigo_triplos_indirectos.py --entrada entrega\output\progfte.ast.json --salida codigo3D\triplos_indirectos.txt
if %errorlevel% neq 0 (
    echo.
    echo Error al generar codigo intermedio.
    exit /b %errorlevel%
)

echo.
echo Proceso de compilacion completo.
