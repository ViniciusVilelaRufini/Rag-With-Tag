@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Painel - RAG with TAG
where py >nul 2>nul && (py -3 programa\painel.py %* & goto fim)
where python >nul 2>nul && (python programa\painel.py %* & goto fim)
echo Python nao encontrado.
echo Instale em https://www.python.org/downloads/ e marque "Add python.exe to PATH".
:fim
if errorlevel 1 pause
if not exist dados pause
