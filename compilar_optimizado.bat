@echo off
setlocal
python -B "%~dp0optimizador\CompilarOptimizado.py" %*
exit /b %errorlevel%
