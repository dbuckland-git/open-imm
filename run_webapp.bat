@echo off
setlocal
cd /d "%~dp0"

if not exist "frontend\dist\index.html" (
  echo Building frontend production bundle...
  pushd frontend
  call npm ci --no-audit --no-fund
  if errorlevel 1 call npm install --no-audit --no-fund
  if errorlevel 1 exit /b 1
  call npm run build
  if errorlevel 1 exit /b 1
  popd
)

echo Starting Open-IMM on http://localhost:8000 ...
python -m uvicorn api.main:app --host 0.0.0.0 --port 8000
