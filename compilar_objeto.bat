@echo off
setlocal
python -B "%~dp0Codigo_Objeto\CompilarObjeto.py" %*
exit /b %errorlevel%
