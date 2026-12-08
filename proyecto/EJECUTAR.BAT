@echo off
masm CODOBJ.ASM;
if errorlevel 1 goto error
link CODOBJ.OBJ;
if errorlevel 1 goto error
CODOBJ.EXE
goto fin
:error
echo Error al compilar o enlazar.
:fin
