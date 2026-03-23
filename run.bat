@echo off
REM Deepfake Detection App - Complete Startup Script

echo.
echo ===============================================================
echo      DEEPFAKE DETECTION AI - Complete Setup & Launch
echo ===============================================================
echo.

REM Check if virtual environment exists
if not exist "venv\" (
    echo [1/5] Creating virtual environment...
    python -m venv venv
    call venv\Scripts\activate.bat
    echo. Installing dependencies...
    pip install --upgrade pip
    pip install -r requirements.txt
    echo [OK] Virtual environment ready
) else (
    echo [1/5] Activating existing virtual environment...
    call venv\Scripts\activate.bat
)

echo.
echo [2/5] Checking installed packages...
pip list | findstr torch > nul
if errorlevel 1 (
    echo. [!] PyTorch not found. Installing...
    pip install --index-url https://download.pytorch.org/whl/cpu torch torchvision
)

echo.
echo [3/5] Generating training data...
if not exist "data\train\real\*" (
    echo. Creating sample training dataset (100 images per class)...
    python create_sample_data.py --out data --n 100
    echo [OK] Training data created
) else (
    echo [OK] Training data already exists
)

echo.
echo [4/5] Training the model...
if not exist "model_finetuned.pth" (
    echo. Starting model training - this may take several minutes...
    python train.py --epochs 15 --batch-size 16
    echo [OK] Model training complete
) else (
    echo [OK] Model already trained
    set /p retrain="Do you want to retrain the model? (y/n): "
    if "!retrain!"=="y" (
        python train.py --epochs 15 --batch-size 16
    )
)

echo.
echo [5/5] Starting the application...
echo.
echo ===============================================================
echo      Application is starting...
echo      Open your browser and go to: http://localhost:5000
echo ===============================================================
echo.

python app.py

pause
