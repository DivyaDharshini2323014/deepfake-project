"""Configuration settings for the deepfake detection application"""
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Flask configuration
DEBUG = os.environ.get('DEBUG', 'True').lower() == 'true'
SECRET_KEY = os.environ.get('FLASK_SECRET', 'change-me-to-a-secure-random-key')
UPLOAD_FOLDER = os.environ.get('UPLOAD_FOLDER', 'uploads')
RESULT_FOLDER = os.environ.get('RESULT_FOLDER', 'static/results')
MAX_CONTENT_LENGTH = int(os.environ.get('MAX_UPLOAD_SIZE', 500 * 1024 * 1024))  # 500MB default

# Allowed file extensions
ALLOWED_IMG_EXTENSIONS = {'png', 'jpg', 'jpeg', 'bmp', 'gif'}
ALLOWED_VIDEO_EXTENSIONS = {'mp4', 'avi', 'mov', 'mkv', 'webm'}

# Model configuration
MODEL_NAME = os.environ.get('MODEL_NAME', 'vit_base_patch16_224')
CONFIDENCE_THRESHOLD = float(os.environ.get('CONFIDENCE_THRESHOLD', 0.65))
MAX_VIDEO_FRAMES = int(os.environ.get('MAX_VIDEO_FRAMES', 8))
DEVICE = os.environ.get('DEVICE', 'cuda')  # or 'cpu'

# MongoDB configuration
MONGO_URI = os.environ.get('MONGO_URI', 'mongodb://localhost:27017/')
MONGO_DB_NAME = os.environ.get('MONGO_DB_NAME', 'deepfake_detector')
MONGO_TIMEOUT = int(os.environ.get('MONGO_TIMEOUT', 5000))  # milliseconds

# Logging configuration
LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO')
LOG_FILE = os.environ.get('LOG_FILE', 'app.log')

# Application mode
DEMO_MODE = os.environ.get('DEMO_MODE', 'False').lower() == 'true'
