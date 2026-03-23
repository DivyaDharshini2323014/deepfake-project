import os
import logging
import base64
import io
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.utils import secure_filename
from PIL import Image
import numpy as np

from model import ModelWrapper
from gradcam_utils import compute_saliency_overlay
from utils import extract_frames
from db import get_mongo_db

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
RESULT_FOLDER = os.path.join(BASE_DIR, 'static', 'results')
ALLOWED_IMG = {'png', 'jpg', 'jpeg', 'bmp'}
ALLOWED_VIDEO = {'mp4', 'avi', 'mov', 'mkv'}

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(RESULT_FOLDER, exist_ok=True)

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['RESULT_FOLDER'] = RESULT_FOLDER
app.secret_key = os.environ.get('FLASK_SECRET', 'change-me-to-a-secure-random-key')

# Initialize model with confidence threshold
model = ModelWrapper(confidence_threshold=0.65)

# Initialize MongoDB
try:
    db = get_mongo_db()
    logger.info("✓ MongoDB connected successfully")
except Exception as e:
    logger.error(f"MongoDB connection failed: {e}")
    logger.warning("Falling back to SQLite")
    db = None


def save_prediction(filename, label, score, explanation, user=None):
    """Save prediction to MongoDB"""
    if db:
        try:
            db.save_prediction(filename, label, score, explanation, user=user)
            logger.info(f"✓ Prediction saved: {filename} -> {label}")
            return True
        except Exception as e:
            logger.error(f"Failed to save prediction: {e}")
            return False
    return False


def get_predictions(limit=20):
    """Retrieve predictions from MongoDB"""
    if db:
        try:
            return db.get_predictions(limit=limit)
        except Exception as e:
            logger.error(f"Failed to retrieve predictions: {e}")
            return []
    return []


def allowed_file(filename, allowed_set):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in allowed_set


@app.route('/')
def index():
    # simple landing page
    return render_template('index.html')


@app.route('/analyze')
def analyze():
    # separate page dedicated to media upload
    return render_template('analyze.html')


@app.route('/about')
def about():
    # show information and recent predictions from database
    preds = get_predictions(limit=20)
    return render_template('about.html', predictions=preds)


@app.route('/learn')
def learn():
    # educational page about deepfakes and detection technology
    return render_template('learn.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        if not username:
            flash('Enter a username', 'error')
            return redirect(url_for('login'))
        session['user'] = username
        flash('Logged in as ' + username, 'success')
        return redirect(url_for('account'))
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.pop('user', None)
    flash('Logged out', 'info')
    return redirect(url_for('index'))


@app.route('/account')
def account():
    user = session.get('user')
    if not user:
        return redirect(url_for('login'))
    return render_template('account.html', user=user)


@app.route('/contact', methods=['GET', 'POST'])
def contact():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        message = request.form.get('message')
        os.makedirs(os.path.join(BASE_DIR, 'data'), exist_ok=True)
        out_file = os.path.join(BASE_DIR, 'data', 'messages.txt')
        with open(out_file, 'a', encoding='utf-8') as f:
            f.write(f"Name: {name}\nEmail: {email}\nMessage: {message}\n---\n")
        flash('Thank you — your message was received.', 'success')
        return redirect(url_for('contact'))
    return render_template('contact.html')


@app.route('/predict', methods=['POST'])
def predict():
    if 'file' not in request.files:
        return redirect(url_for('index'))
    file = request.files['file']
    if file.filename == '':
        return redirect(url_for('index'))

    filename = secure_filename(file.filename)
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(filepath)

    if allowed_file(filename, ALLOWED_IMG):
        try:
            img = Image.open(filepath).convert('RGB')
            label, score, tensor = model.predict_with_tensor(img)
            
            # Handle uncertain predictions (confidence below threshold)
            if label == -1:
                explanation = (
                    f"The model confidence ({score:.4f}) was below the threshold (0.65). "
                    "This image is ambiguous to the model. Please upload a clearer image."
                )
                # Still save to database, but with label "Uncertain"
                save_prediction(filename, "Uncertain", float(score), explanation, user=session.get('user'))
                return render_template('result.html', 
                                     label="Uncertain", 
                                     score=round(float(score), 4), 
                                     explanation=explanation,
                                     image_url=None)
            
            # Generate overlay at original image size
            overlay = compute_saliency_overlay(model.model, tensor, int(label), orig_size=img.size)
            out_name = f'result_{filename}'
            out_path = os.path.join(app.config['RESULT_FOLDER'], out_name)
            overlay.save(out_path)
            web_path = os.path.relpath(out_path, BASE_DIR).replace('\\', '/')
            
            # Convert numeric label into human-readable class name
            label_str = model.class_names[int(label)].capitalize()
            
            # Include confidence in explanation
            if label_str == 'Fake':
                explanation = (
                    f"The model predicted Fake with {score:.1%} confidence; "
                    "it identified visual artifacts commonly present in manipulated media."
                )
            else:
                explanation = (
                    f"The model predicted Real with {score:.1%} confidence; "
                    "it detected features consistent with authentic content."
                )
            
            # Persist to database
            save_prediction(filename, label_str, float(score), explanation, user=session.get('user'))
            return render_template('result.html', image_url='/' + web_path,
                                   label=label_str, score=round(float(score), 4), explanation=explanation)
        except Exception as e:
            logger.error(f"Error processing image: {e}")
            flash('Error processing image. Please try again.', 'error')
            return redirect(url_for('analyze'))

    elif allowed_file(filename, ALLOWED_VIDEO):
        try:
            frames = extract_frames(filepath, max_frames=8, resize=None)
            if not frames:
                flash('Could not extract frames from video.', 'error')
                return redirect(url_for('analyze'))
            
            # Accumulate counts; track highest-confidence predictions
            label_counts = {0: 0, 1: 0, -1: 0}  # -1 = uncertain
            fake_score = -1.0
            fake_overlay_path = None
            fake_frame = None
            real_score = -1.0
            real_overlay_path = None
            real_frame = None
            
            for i, frame in enumerate(frames):
                img = Image.fromarray(frame).convert('RGB')
                label, score, tensor = model.predict_with_tensor(img)
                label_counts[label] = label_counts.get(label, 0) + 1
                
                # Skip overlay generation for uncertain predictions
                if label == -1:
                    continue
                
                # Keep highest-confidence fake frame
                if label == 0 and score > fake_score:
                    overlay = compute_saliency_overlay(model.model, tensor, int(label), orig_size=img.size)
                    out_name = f'result_{os.path.splitext(filename)[0]}_frame{i}.jpg'
                    out_path = os.path.join(app.config['RESULT_FOLDER'], out_name)
                    overlay.save(out_path)
                    fake_score = score
                    fake_overlay_path = out_path
                    fake_frame = i
                
                # Keep highest-confidence real frame
                elif label == 1 and score > real_score:
                    overlay = compute_saliency_overlay(model.model, tensor, int(label), orig_size=img.size)
                    out_name = f'result_{os.path.splitext(filename)[0]}_frame{i}.jpg'
                    out_path = os.path.join(app.config['RESULT_FOLDER'], out_name)
                    overlay.save(out_path)
                    real_score = score
                    real_overlay_path = out_path
                    real_frame = i
            
            # Determine final label by majority vote (excluding uncertain)
            confident_frames = label_counts[0] + label_counts[1]
            if confident_frames == 0:
                explanation = (
                    f"The model was uncertain about {len(frames)} frames. "
                    "Unable to make a confident prediction. Please upload a clearer video."
                )
                save_prediction(filename, "Uncertain", 0.5, explanation, user=session.get('user'))
                return render_template('result.html', 
                                     label="Uncertain", 
                                     score=0.5, 
                                     explanation=explanation,
                                     image_url=None)
            
            # Final decision
            if label_counts[0] > label_counts[1]:
                final_label = 0
                final_score = fake_score
                overlay_path = fake_overlay_path
                frame_index = fake_frame
            else:
                final_label = 1
                final_score = real_score
                overlay_path = real_overlay_path
                frame_index = real_frame
            
            if overlay_path is None:
                flash('Could not generate result overlay.', 'error')
                return redirect(url_for('analyze'))
            
            web_path = os.path.relpath(overlay_path, BASE_DIR).replace('\\', '/')
            label_text = model.class_names[final_label].capitalize()
            
            if label_text == 'Fake':
                explanation = (
                    f"The model predicted Fake ({label_counts[0]}/{confident_frames} frames, "
                    f"confidence {final_score:.1%}); it identified visual artifacts in the video."
                )
            else:
                explanation = (
                    f"The model predicted Real ({label_counts[1]}/{confident_frames} frames, "
                    f"confidence {final_score:.1%}); it detected authentic features in the video."
                )
            
            # Save video prediction
            save_prediction(filename, label_text, float(final_score), explanation, user=session.get('user'))
            return render_template('result.html', image_url='/' + web_path,
                                   label=label_text, score=round(float(final_score), 4), 
                                   frame_index=frame_index, explanation=explanation)
        except Exception as e:
            logger.error(f"Error processing video: {e}")
            flash('Error processing video. Please try again.', 'error')
            return redirect(url_for('analyze'))
    else:
        return redirect(url_for('index'))


@app.route('/api/stats')
def api_stats():
    """Get prediction statistics"""
    stats = {}
    if db:
        try:
            db_stats = db.get_prediction_stats()
            for stat in db_stats:
                label = stat.get('_id')
                stats[label] = {
                    'count': stat.get('count', 0),
                    'avg_confidence': round(stat.get('avg_score', 0), 4)
                }
        except Exception as e:
            logger.error(f"Failed to get stats: {e}")
            return jsonify({'error': 'Failed to get stats'}), 500
    
    return jsonify(stats)


@app.route('/api/predictions')
def api_predictions():
    """Get recent predictions as JSON"""
    limit = request.args.get('limit', default=20, type=int)
    preds = get_predictions(limit=min(limit, 100))  # Max 100
    
    # Convert to JSON-serializable format
    result = []
    for pred in preds:
        result.append({
            'id': pred.get('_id'),
            'filename': pred.get('filename'),
            'label': pred.get('label'),
            'confidence': pred.get('score'),
            'explanation': pred.get('explanation'),
            'timestamp': pred.get('timestamp').isoformat() if pred.get('timestamp') else None,
            'user': pred.get('user')
        })
    
    return jsonify(result)


@app.route('/webcam')
def webcam():
    """Webcam capture page"""
    return render_template('webcam.html')


@app.route('/api/webcam-predict', methods=['POST'])
def webcam_predict():
    """Process webcam capture for deepfake detection"""
    try:
        data = request.json
        if not data or 'image' not in data:
            return jsonify({'error': 'No image provided'}), 400
        
        # Decode base64 image from webcam
        image_data = data['image'].split(',')[1]  # Remove data:image/png;base64, prefix
        image_bytes = base64.b64decode(image_data)
        img = Image.open(io.BytesIO(image_bytes)).convert('RGB')
        
        # Make prediction
        label, score, tensor = model.predict_with_tensor(img)
        
        # Handle uncertain predictions
        if label == -1:
            return jsonify({
                'label': 'Uncertain',
                'score': round(float(score), 4),
                'confidence': f"{score*100:.1f}%",
                'explanation': f'The model confidence ({score:.4f}) was below the threshold (0.65). '
                              f'The image is ambiguous. Please try again.',
                'is_fake': None,
                'overlay_url': None
            })
        
        # Generate saliency overlay
        overlay = compute_saliency_overlay(model.model, tensor, int(label), orig_size=img.size)
        
        # Convert overlay to base64
        overlay_bytes = io.BytesIO()
        overlay.save(overlay_bytes, format='PNG')
        overlay_bytes.seek(0)
        overlay_base64 = base64.b64encode(overlay_bytes.getvalue()).decode()
        
        label_str = model.class_names[int(label)].capitalize()
        is_fake = label_str == 'Fake'
        
        # Generate explanation
        if is_fake:
            explanation = (
                f"🔴 DEEPFAKE DETECTED!\n\n"
                f"Confidence: {score*100:.1f}%\n"
                f"The model identified visual artifacts commonly found in deepfakes "
                f"such as unnatural eye movements, skin texture anomalies, or temporal inconsistencies."
            )
        else:
            explanation = (
                f"✅ AUTHENTIC CONTENT\n\n"
                f"Confidence: {score*100:.1f}%\n"
                f"The model detected natural features consistent with authentic facial content."
            )
        
        # Save prediction
        save_prediction('webcam_capture.jpg', label_str, float(score), explanation, user=session.get('user'))
        
        return jsonify({
            'label': label_str,
            'score': round(float(score), 4),
            'confidence': f"{score*100:.1f}%",
            'is_fake': is_fake,
            'explanation': explanation,
            'overlay_url': f'data:image/png;base64,{overlay_base64}'
        })
    
    except Exception as e:
        logger.error(f"Webcam prediction error: {e}")
        return jsonify({'error': f'Prediction failed: {str(e)}'}), 500


@app.errorhandler(404)
def not_found(e):
    """Handle 404 errors"""
    return render_template('error.html', 
                         error_code=404,
                         error_title='Page Not Found',
                         error_message='The page you are looking for does not exist.'), 404


@app.errorhandler(500)
def server_error(e):
    """Handle 500 errors"""
    logger.error(f"Server error: {e}")
    return render_template('error.html',
                         error_code=500,
                         error_title='Server Error',
                         error_message='An internal server error occurred. Our team has been notified.',
                         error_details=str(e) if app.debug else None), 500


if __name__ == '__main__':
    app.run(debug=True)
