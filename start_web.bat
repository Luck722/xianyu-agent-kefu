@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ========================================
echo  闲鱼智能客服 Web 控制台
echo  访问地址: http://localhost:8080
echo ========================================
python -m web.app
pause
