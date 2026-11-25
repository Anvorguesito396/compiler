@echo off
setlocal
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
python -X utf8 -B "%~dp0Codigo_Objeto\CompilarObjeto_v2.py" %*
exit /b %errorlevel%
