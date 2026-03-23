#!/usr/bin/env python
"""
Setup verification script for Deepfake Detection application.
Checks that all dependencies are installed and configured correctly.
"""

import sys
import importlib
import os
from pathlib import Path

def check_import(module_name, package_name=None):
    """Check if a module can be imported"""
    try:
        importlib.import_module(module_name)
        print(f"✓ {module_name}")
        return True
    except ImportError:
        print(f"✗ {module_name} NOT INSTALLED")
        if package_name:
            print(f"  Install with: pip install {package_name}")
        return False

def check_file(filepath, description):
    """Check if required file exists"""
    if Path(filepath).exists():
        print(f"✓ {description}: {filepath}")
        return True
    else:
        print(f"✗ {description} NOT FOUND: {filepath}")
        return False

def main():
    print("\n" + "="*60)
    print("🔍 DEEPFAKE DETECTION - SETUP VERIFICATION")
    print("="*60 + "\n")
    
    all_ok = True
    
    # Check Python version
    print("📌 Python Version:")
    print(f"   {sys.version}")
    if sys.version_info < (3, 8):
        print("   ✗ Python 3.8+ required")
        all_ok = False
    else:
        print("   ✓ OK")
    
    print("\n📦 Required Dependencies:")
    required = [
        ("flask", "flask"),
        ("PIL", "Pillow"),
        ("cv2", "opencv-python"),
        ("torch", "torch"),
        ("torchvision", "torchvision"),
        ("timm", "timm"),
        ("pymongo", "pymongo"),
        ("sklearn.metrics", "scikit-learn"),
    ]
    
    missing = []
    for module, package in required:
        if not check_import(module, package):
            missing.append(package)
            all_ok = False
    
    print("\n📂 Required Files:")
    required_files = [
        ("app.py", "Main application"),
        ("model.py", "Model wrapper"),
        ("train.py", "Training script"),
        ("db.py", "Database module"),
        ("config.py", "Configuration"),
        ("requirements.txt", "Dependencies"),
        (".env.example", "Environment template"),
        ("README.md", "Documentation"),
        ("DEPLOYMENT.md", "Deployment guide"),
    ]
    
    for filepath, desc in required_files:
        if not check_file(filepath, desc):
            all_ok = False
    
    print("\n📂 Required Directories:")
    required_dirs = [
        ("data", "Data directory"),
        ("templates", "HTML templates"),
        ("static", "Static files"),
        ("uploads", "Upload directory"),
    ]
    
    for dirname, desc in required_dirs:
        if Path(dirname).exists():
            print(f"✓ {desc}: {dirname}")
        else:
            print(f"ℹ {desc} NOT FOUND (will be created): {dirname}")
    
    print("\n🔧 Configuration Check:")
    env_path = Path(".env")
    if env_path.exists():
        print("✓ .env file found")
        # Check for critical settings
        with open(".env") as f:
            env_content = f.read()
            if "MONGO_URI" in env_content:
                print("  ✓ MONGO_URI configured")
            else:
                print("  ℹ MONGO_URI not set (will use default)")
    else:
        print("ℹ .env file not found - will use defaults")
        print("  Action: cp .env.example .env")
    
    print("\n🔗 MongoDB Connection:")
    try:
        from pymongo import MongoClient
        try:
            client = MongoClient('mongodb://localhost:27017/', serverSelectionTimeoutMS=2000)
            client.admin.command('ping')
            print("✓ MongoDB is running locally")
        except Exception as e:
            print(f"ℹ MongoDB not running: {e}")
            print("  Action: Start MongoDB (mongod) or configure MONGO_URI in .env")
    except ImportError:
        print("✗ PyMongo not installed")
        all_ok = False
    
    print("\n✨ Summary:")
    if all_ok and not missing and Path(".env").exists():
        print("✅ Setup looks good! You can start with:")
        print("   python app.py")
    elif all_ok and missing:
        print("⚠️  Some dependencies missing. Install with:")
        print(f"   pip install {' '.join(missing)}")
    else:
        print("⚠️  Setup incomplete. Address issues above.")
    
    print("\n📖 Next Steps:")
    print("1. Configure MongoDB (local or Atlas)")
    print("2. Copy .env.example to .env and configure")
    print("3. Train model: python train.py --data data")
    print("4. Run app: python app.py")
    print("5. Visit: http://127.0.0.1:5000/")
    
    print("\n📚 Documentation:")
    print("- README.md: General documentation")
    print("- DEPLOYMENT.md: Production deployment")
    print("- CHANGELOG.md: Version history")
    print("\n" + "="*60 + "\n")
    
    return 0 if all_ok else 1

if __name__ == "__main__":
    sys.exit(main())
