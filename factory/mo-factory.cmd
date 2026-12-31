@echo off
rem Bam dup file nay de mo trang factory. Dong cua so nay thi viec dang chay cung dung.
chcp 65001 >nul
title AI Factory
cd /d "%~dp0.."
python -m factory.web --open
if errorlevel 1 pause
