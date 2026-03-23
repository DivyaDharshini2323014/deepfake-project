# 🔍 Deepfake Detection Web App (ViT)

A production-ready Flask application for detecting deepfakes using Vision Transformer (ViT) with MongoDB integration, confidence thresholding, and explainable AI visualizations.

## ✨ New Features (Latest Update)

- **MongoDB Integration**: Replace SQLite with MongoDB for scalable data storage
- **Confidence Threshold**: Prevents false predictions with a configurable confidence threshold (default: 65%)
- **Improved Training**: Enhanced training script with data augmentation, validation metrics (F1, Precision, Recall), and early stopping
- **Better Error Handling**: Comprehensive error handling and logging throughout the application
- **API Endpoints**: REST API for statistics and predictions (`/api/stats`, `/api/predictions`)
- **Configuration Management**: Environment-based configuration using `.env` files
- **Uncertain Predictions**: Gracefully handles ambiguous samples that fall below confidence threshold

## 🚀 Quick Start

### Prerequisites
- Python 3.8+
- MongoDB (for production) or use local MongoDB
- CUDA GPU (optional, but recommended for faster inference)

### 1. Clone and Setup Environment

```bash
# Create virtual environment
python -m venv venv
venv\Scripts\activate  # Windows
# source venv/bin/activate  # Unix/MacOS

# Install PyTorch (choose your system)
# CPU-only:
pip install --index-url https://download.pytorch.org/whl/cpu torch torchvision

# CUDA 11.8:
pip install --index-url https://download.pytorch.org/whl/cu118 torch torchvision

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
# Copy example config
cp .env.example .env

# Edit .env with your settings
# Set MONGO_URI to your MongoDB instance
```

### 3. Run the Application

```bash
python app.py
```

Open http://127.0.0.1:5000/ in your browser.

## 📚 Training the Model

The pre-trained ViT model works out of the box, but for better accuracy on your specific dataset:

### Step 1: Prepare Dataset

Organize your images/videos into train/val splits:

```
data/
├── train/
│   ├── fake/        (fake images/frames)
│   └── real/        (real images/frames)
└── val/
    ├── fake/
    └── real/
```

Generate sample data for testing:
```bash
python create_sample_data.py --out data
```

Or use the `organize_dataset.py` to organize your dataset:
```bash
python organize_dataset.py --source /path/to/images --output data
```

### Step 2: Train Model

```bash
python train.py --data data --epochs 20 --batch 32 --lr 2e-4
```

**Training Parameters:**
- `--epochs`: Number of epochs (default: 20)
- `--batch`: Batch size (default: 32)
- `--lr`: Learning rate (default: 2e-4)
- `--unfreeze-layers`: Number of transformer blocks to fine-tune (default: 5)
- `--patience`: Early stopping patience (default: 5)

The training script will:
- ✅ Apply aggressive data augmentation automatically
- ✅ Track F1, Precision, and Recall metrics
- ✅ Save the best model based on F1 score
- ✅ Use early stopping to prevent overfitting
- ✅ Unfreeze last 5 transformer blocks for efficient fine-tuning

### Step 3: Use Trained Model

The trained model is automatically loaded from `model_finetuned.pth` when it exists.

## 🎯 Model Features

### Confidence Threshold
- **Default**: 0.65 (65%) - only make predictions this confident
- **Prevents false positives**: Low-confidence samples marked as "Uncertain"
- **Configurable**: Set `CONFIDENCE_THRESHOLD` in `.env`
- **Why it helps**: Reduces false outputs by refusing to guess on ambiguous samples

### Explainability
- Gradient-based saliency maps show which regions influenced the prediction
- Heatmap overlay highlights important features
- Helps users understand why the model made its decision

### Video Processing
- Extracts up to 8 frames (configurable: `MAX_VIDEO_FRAMES`)
- Performs majority voting across frames
- Shows individual frame predictions
- More robust than single-frame analysis

## 📊 API Endpoints

### Get Statistics
```bash
GET /api/stats
```
Returns prediction statistics (count and average confidence per label)

### Get Recent Predictions
```bash
GET /api/predictions?limit=20
```
Returns recent predictions as JSON

### Standard Web Routes
- `GET /` - Landing page
- `GET /analyze` - Upload interface
- `GET /about` - Recent predictions
- `POST /predict` - Process image/video
- `GET /login` - User login
- `POST /contact` - Contact form

## 🗄️ Database

### MongoDB Setup (Recommended)

**Local MongoDB:**
```bash
# Install MongoDB Community Edition
# Start the service
mongod
```

**MongoDB Atlas (Cloud):**
1. Create account at https://www.mongodb.com/cloud/atlas
2. Create cluster and get connection string
3. Set in `.env`:
```
MONGO_URI=mongodb+srv://user:password@cluster.mongodb.net/
```

### Database Structure

**Collections created automatically:**
- `predictions`: All predictions with metadata
- `users`: User session information

Indexes are automatically created for fast queries.

## ⚙️ Configuration

Edit `.env` file to customize:

```env
# Model
CONFIDENCE_THRESHOLD=0.65          # Min confidence to make prediction
MAX_VIDEO_FRAMES=8                  # Frames to extract from video
MODEL_NAME=vit_base_patch16_224    # Transformer model to use

# Database
MONGO_URI=mongodb://localhost:27017/
MONGO_DB_NAME=deepfake_detector

# Upload
MAX_UPLOAD_SIZE=500000000           # 500MB max file

# Logging
LOG_LEVEL=INFO
DEBUG=False  # Set to True only in development
```

## 📈 Improving Accuracy

### On Your Custom Dataset

1. **Collect more data**: 500+ images per class minimum, 1000+ recommended
2. **Balance classes**: Equal number of fake and real samples
3. **Higher resolution**: Use original image resolution when possible
4. **Data diversity**: Varied lighting, angles, ethnicities, expressions
5. **Train longer**: `--epochs 30` to `--epochs 50`
6. **Lower learning rate**: `--lr 1e-4` or `--lr 5e-5` for better stability
7. **Larger model**: Try `vit_large_patch16_224` (requires more VRAM)

### Training Tips

```bash
# Conservative fine-tuning (recommended for small datasets)
python train.py --data data --epochs 30 --batch 16 --lr 1e-4 --unfreeze-layers 3

# Aggressive training (for large, diverse datasets)
python train.py --data data --epochs 50 --batch 32 --lr 2e-4 --unfreeze-layers 8

# With GPU acceleration for faster training
CUDA_VISIBLE_DEVICES=0 python train.py --data data --epochs 50 --batch 64 --lr 2e-4
```

## 🔍 Understanding Predictions

- **Fake (>65% confidence)**: Model is confident it's manipulated
- **Real (>65% confidence)**: Model is confident it's authentic
- **Uncertain (<65% confidence)**: Model isn't sure - image is ambiguous
  - Try with a clearer image
  - May indicate the model needs more training data in this category

## ⚡ Performance Optimization

1. **Enable GPU** (5-10x faster):
   ```bash
   pip install --index-url https://download.pytorch.org/whl/cu118 torch torchvision
   ```

2. **Batch predictions** during training (faster than individual)

3. **Use model quantization** for edge deployment (coming soon)

4. **Reduce resolution** for faster inference (currently 224x224)

## 🆘 Troubleshooting

### MongoDB Connection Failed
```
ERROR: Failed to connect to MongoDB
```
**Solution:**
- Ensure MongoDB is running: `mongod`
- Check MongoDB URI in `.env`
- Test connection: `python -c "from pymongo import MongoClient; MongoClient('mongodb://localhost:27017/', serverSelectionTimeoutMS=5000).admin.command('ping')"`

### Low Accuracy / False Predictions
**Solution:**
- Train on your own data (see "Training the Model" section)
- Increase epochs: `--epochs 50`
- Lower learning rate: `--lr 1e-4`
- Collect more diverse training data
- Check class balance in your dataset

### Out of Memory (OOM)
**Solution:**
- Reduce batch size: `--batch 8`
- Use CPU training: `DEVICE=cpu` in `.env`
- Reduce max video frames: `MAX_VIDEO_FRAMES=4`
- Close other applications

### Slow Predictions on CPU
**Solution:**
- Install CUDA version of PyTorch
- Use smaller model: `MODEL_NAME=vit_small_patch16_224`
- Enable GPU: `DEVICE=cuda`

## 📂 Project Structure

```
├── app.py                 # Main Flask application
├── model.py              # Vision Transformer wrapper
├── train.py              # Training script with metrics
├── db.py                 # MongoDB operations (NEW)
├── config.py             # Configuration management (NEW)
├── gradcam_utils.py      # Explainability visualizations
├── utils.py              # Video frame extraction
├── requirements.txt      # Python dependencies
├── .env.example           # Environment template (NEW)
├── README.md             # This file
├── data/                 # Dataset directory
├── static/               # CSS, results, visualizations
├── templates/            # HTML templates
└── uploads/              # Temporary file uploads
```

## 🔒 Security Best Practices

1. **Change Flask Secret** (required for production):
   ```bash
   export FLASK_SECRET="$(python -c 'import secrets; print(secrets.token_hex(32))')"
   ```

2. **MongoDB Authentication**:
   ```
   MONGO_URI=mongodb+srv://username:password@cluster.mongodb.net/
   ```

3. **File Size Limits**: Set `MAX_UPLOAD_SIZE` to prevent abuse

4. **HTTPS in Production**: Use nginx reverse proxy with SSL

5. **Disable Debug Mode**: Set `DEBUG=False` in production

## 🚀 Deployment

### Docker (Coming Soon)
```bash
docker build -t deepfake-detector .
docker run -p 5000:5000 deepfake-detector
```

### Heroku
```bash
heroku create your-app
git push heroku main
```

### AWS/Azure
- Deploy Flask app on EC2/App Service
- Use MongoDB Atlas for database
- Configure environment variables in deployment settings

## 🤝 Contributing

Improvements welcome! Areas to enhance:
- Multi-model ensemble methods
- Real-time video stream processing
- Web dashboard with analytics
- Mobile app
- Docker containerization
- Model explainability improvements

## 📄 License

MIT License

## 🙏 Acknowledgments

- **Vision Transformer (ViT)**: google-research/vision_transformer
- **TIMM**: ross-wightman/pytorch-image-models
- **Flask**: https://flask.palletsprojects.com/
- **Flask-PyMongo**: https://flask-pymongo.readthedocs.io/

