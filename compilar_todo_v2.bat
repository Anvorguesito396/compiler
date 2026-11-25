@echo off
setlocal
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
echo =======================================================
echo Analisis y codigo intermedio V2
echo =======================================================
python -X utf8 -B "%~dp0codigo3D\Codigo_triplos_indirectos_v2.py" %*
set "resultado=%errorlevel%"
if not "%resultado%"=="0" (
    echo.
    echo Compilacion detenida. Las salidas V2 han sido invalidadas.
    exit /b %resultado%
)
echo.
echo Proceso V2 completo. Salidas en codigo3D\output_v2.
exit /b 0
