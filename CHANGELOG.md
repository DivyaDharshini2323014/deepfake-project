# Changelog

All notable changes to this project will be documented in this file.

## [2.0.0] - 2024 (Current)

### 🎉 Major Improvements

#### Database
- **Added**: MongoDB integration as primary database
- **Removed**: SQLite dependency
- **New file**: `db.py` - MongoDB connection and operations
- **Benefits**: Scalability, better querying, easier cloud deployment

#### Model & Predictions
- **Added**: Confidence threshold (default: 0.65)
- **Added**: Handles "Uncertain" predictions when confidence below threshold
- **Improved**: Better explanation messages with confidence percentages
- **Added**: `get_full_predictions()` method for debugging
- **Fixed**: Prevents false positive predictions by refusing low-confidence guesses

#### Training
- **Enhanced**: `train.py` with multiple improvements:
  - Added data augmentation (rotation, color jitter, blur, erasure)
  - Added validation metrics: Precision, Recall, F1 Score
  - Added Cosine Annealing learning rate scheduler
  - Added early stopping (patience-based)
  - Improved model unfreezing strategy (last N blocks instead of all frozen)
  - Added gradient clipping for stability
  - Better logging with progress info
  - Save best model based on F1 score (not just accuracy)
  - Confusion matrix logging per epoch

#### Application Features
- **Added**: REST API endpoints
  - `GET /api/stats` - Prediction statistics
  - `GET /api/predictions` - Recent predictions as JSON
- **Added**: Error handlers (404, 500)
- **Added**: Comprehensive logging throughout
- **Added**: Better error messages to users
- **Improved**: Video processing with better frame analysis
- **Improved**: Image processing with uncertainty handling

#### Configuration
- **New file**: `config.py` - Centralized configuration
- **New file**: `.env.example` - Configuration template
- **Added**: Environment-based configuration
- **Supported variables**:
  - `MONGO_URI` - MongoDB connection string
  - `MONGO_DB_NAME` - Database name
  - `CONFIDENCE_THRESHOLD` - Minimum confidence for predictions
  - `FLASK_SECRET` - Flask secret key
  - `MAX_UPLOAD_SIZE` - Max file upload size
  - `LOG_LEVEL` - Logging level
  - And more...

#### Documentation
- **New file**: `DEPLOYMENT.md` - Comprehensive deployment guide
- **Updated**: `README.md` - Complete rewrite with:
  - Setup instructions
  - Training guide with parameters
  - API documentation
  - Troubleshooting section
  - Performance tuning tips
  - Security best practices
  - MongoDB setup guide
  - Deployment options (Heroku, AWS, Docker, Azure)

#### Dependencies
- **Added**: pymongo (MongoDB client)
- **Added**: python-dotenv (Environment configuration)
- **Added**: scikit-learn (Metrics: precision, recall, F1)
- **Added**: flask-cors (CORS support)

### 🔧 Bug Fixes

- Video processing now handles frames returned as -1 (uncertain) properly
- Image upload no longer crashes on failure  
- Database operations fail gracefully with fallback
- Fixed gradient clipping in training loop
- Improved error messages for file upload failures

### 📊 Metrics & Monitoring

- **Epoch-level metrics**: Train/val loss, accuracy, F1, precision, recall
- **Confusion matrix**: Shows TN, TP, FN, FP per epoch
- **Database statistics**: `/api/stats` endpoint tracks predictions
- **Better logging**: All important events logged with timestamps

### 🚀 Performance Changes

- **Data Augmentation**: Randomized transforms improve robustness
- **Early Stopping**: Prevents overfitting, saves training time
- **Efficient Fine-tuning**: Only unfreeze last N blocks (default: 5)
- **Learning Rate Schedule**: Cosine annealing for better convergence

### 🔒 Security Improvements

- `FLASK_SECRET` must be explicitly set (no more default)
- MongoDB authentication support
- File size limits configurable
- Better input validation
- CORS support for API

### 📝 Code Quality

- Added logging throughout application
- Better error messages
- Cleaner code organization
- Type hints in critical functions
- Comprehensive docstrings

## [1.0.0] - Original Release

### ✨ Initial Features

- Vision Transformer (ViT) based deepfake detection
- Support for image and video uploads
- Saliency map visualization via GradCAM
- Web interface with multiple pages (home, analyze, about, account, contact)
- Simple SQLite database for predictions
- User authentication (basic session-based)
- Majority voting for video frame classification
- Pretrained ViT model with custom 2-class head

### 📁 Project Structure
- Flask-based web application
- PyTorch for model inference
- OpenCV for video processing
- PIL for image processing

---

## Migration Guide: 1.0 → 2.0

### For Users

1. **Install MongoDB**:
   ```bash
   # Local
   brew install mongodb-community
   mongod
   
   # Or use MongoDB Atlas (cloud) - free tier available
   ```

2. **Update environment**:
   ```bash
   cp .env.example .env
   # Edit .env with your MongoDB connection
   ```

3. **Update dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Run application** (same as before):
   ```bash
   python app.py
   ```

### For Developers

1. **New import**: `from db import get_mongo_db`
2. **Replace SQLite calls** with `db.save_prediction()` and `db.get_predictions()`
3. **Add logging**: `import logging; logger = logging.getLogger(__name__)`
4. **Update training**: Use new parameters like `--unfreeze-layers`, `--patience`

### Database Migration (Optional)

If you have existing SQLite data and want to migrate to MongoDB:

```python
import sqlite3
from db import get_mongo_db

# Read from SQLite
conn = sqlite3.connect('data/predictions.db')
c = conn.cursor()
c.execute('SELECT filename, label, score, explanation, timestamp FROM predictions')
rows = c.fetchall()
conn.close()

# Write to MongoDB
db = get_mongo_db()
for filename, label, score, explanation, timestamp in rows:
    db.save_prediction(filename, label, score, explanation)
```

---

## Planned Features (Roadmap)

- [ ] Multi-model ensemble for better accuracy
- [ ] Real-time video stream processing
- [ ] Web dashboard with analytics
- [ ] Mobile app (React Native)
- [ ] Docker containerization
- [ ] Model quantization for edge deployment
- [ ] Batch API for processing multiple files
- [ ] Advanced explainability (SHAP, attention maps)
- [ ] User feedback loop for continuous improvement
- [ ] Fine-tuning interface in web UI
- [ ] Support for other architectures (ResNet, DenseNet)
- [ ] Benchmark results and model comparison

---

## Known Issues

- Video processing limited to 8 frames for performance
- Large models require GPU for reasonable inference time
- MongoDB Atlas free tier has data limits
- Confidence threshold may need tuning for different datasets

## Contributing

See README.md for contribution guidelines.

## Support

For issues or questions:
- Check DEPLOYMENT.md for deployment issues
- Check README.md troubleshooting section
- Review logs: `cat app.log`
