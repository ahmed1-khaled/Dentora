@echo off
setlocal
if "%~1"=="" goto :usage
if "%~2"=="" goto :usage
python "%~dp0tools\evaluate_full_image_validation.py" --model "%~dp0best.pt" --images "%~1" --labels "%~2" --out "%~dp0evaluation\reproduced_validation.json" --imgsz 640 --tile-fraction 0.60 --grid 2 --nms-iou 0.02 --device 0 --conf-floor 0.001
echo.
echo Evaluation finished. See evaluation\reproduced_validation.json
pause
exit /b %ERRORLEVEL%
:usage
echo Usage: RUN_VALIDATION.cmd "path\to\images\val" "path\to\labels\val"
pause
exit /b 2