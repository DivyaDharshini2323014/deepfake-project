#!/usr/bin/env pwsh

# Deepfake Detection App - PowerShell Startup Script

Write-Host "`n==============================================================="
Write-Host "      DEEPFAKE DETECTION AI - Complete Setup & Launch"
Write-Host "===============================================================`n"

# Step 1: Virtual Environment
Write-Host "[1/5] Setting up virtual environment..." -ForegroundColor Cyan
if (-not (Test-Path "venv")) {
    Write-Host "Creating new virtual environment..."
    python -m venv venv
    & .\venv\Scripts\Activate.ps1
    Write-Host "Installing dependencies..."
    pip install --upgrade pip
    pip install -r requirements.txt
} else {
    Write-Host "Activating existing virtual environment..."
    & .\venv\Scripts\Activate.ps1
}
Write-Host "[OK] Virtual environment ready`n" -ForegroundColor Green

# Step 2: Check PyTorch
Write-Host "[2/5] Checking PyTorch installation..." -ForegroundColor Cyan
$pytorchCheck = pip list | Select-String "torch"
if (-not $pytorchCheck) {
    Write-Host "Installing PyTorch (CPU)..." -ForegroundColor Yellow
    pip install --index-url https://download.pytorch.org/whl/cpu torch torchvision
}
Write-Host "[OK] PyTorch ready`n" -ForegroundColor Green

# Step 3: Generate Training Data
Write-Host "[3/5] Preparing training data..." -ForegroundColor Cyan
$trainPath = "data/train/real"
if (-not (Test-Path $trainPath)) {
    Write-Host "Creating sample training dataset (100 images per class)..." -ForegroundColor Yellow
    python create_sample_data.py --out data --n 100
    Write-Host "[OK] Training data created" -ForegroundColor Green
} else {
    Write-Host "[OK] Training data already exists" -ForegroundColor Green
}
Write-Host "`n"

# Step 4: Train Model
Write-Host "[4/5] Model training..." -ForegroundColor Cyan
if (-not (Test-Path "model_finetuned.pth")) {
    Write-Host "Starting model training - this may take several minutes..." -ForegroundColor Yellow
    python train.py --epochs 15 --batch-size 16
    Write-Host "[OK] Model training complete" -ForegroundColor Green
} else {
    Write-Host "[OK] Pre-trained model exists" -ForegroundColor Green
    $retrain = Read-Host "Do you want to retrain the model? (y/n)"
    if ($retrain -eq "y") {
        python train.py --epochs 15 --batch-size 16
    }
}
Write-Host "`n"

# Step 5: Start Application
Write-Host "[5/5] Launching application..." -ForegroundColor Cyan
Write-Host "`n==============================================================="
Write-Host "]  Application is starting..."
Write-Host "]  Open your browser: http://localhost:5000"
Write-Host "===============================================================`n"

python app.py

Write-Host "`nApplication stopped. Press any key to exit..."
Read-Host
