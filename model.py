import os
import torch
import torch.nn.functional as F
from torchvision import transforms
from PIL import Image
import timm
import logging

logger = logging.getLogger(__name__)


class ModelWrapper:
    def __init__(self, model_name='vit_base_patch16_224', device=None, confidence_threshold=0.65):
        """
        Initialize model wrapper
        
        Args:
            model_name: Name of the pretrained model
            device: Device to run model on
            confidence_threshold: Minimum confidence score (0-1) to make a prediction
                                 Below this threshold returns "Uncertain"
        """
        self.device = device or ('cuda' if torch.cuda.is_available() else 'cpu')
        self.model = timm.create_model(model_name, pretrained=True)
        self.confidence_threshold = confidence_threshold
        
        # replace head with 2-class classifier (untrained initially)
        in_features = self.model.head.in_features if hasattr(self.model, 'head') else None
        if in_features is not None:
            self.model.head = torch.nn.Linear(in_features, 2)
        self.model.to(self.device).eval()
        
        # class order matches alphabetical folder names used during training
        self.class_names = ['fake', 'real']

        # Attempt to auto-load a fine-tuned checkpoint if present
        try:
            ckpt_path = os.path.join(os.path.dirname(__file__), 'model_finetuned.pth')
            if os.path.exists(ckpt_path):
                ckpt = torch.load(ckpt_path, map_location=self.device)
                if 'model_state' in ckpt:
                    self.model.load_state_dict(ckpt['model_state'], strict=False)
                else:
                    self.model.load_state_dict(ckpt, strict=False)
                logger.info(f'✓ Loaded checkpoint from {ckpt_path}')
                
                # Log model metrics if available
                if 'metrics' in ckpt:
                    metrics = ckpt['metrics']
                    logger.info(f"Model metrics - Accuracy: {metrics.get('val_acc', 'N/A'):.4f}, "
                               f"F1: {metrics.get('val_f1', 'N/A'):.4f}")
            else:
                logger.warning('Using untrained model head - fine-tune with train.py for better results')
        except Exception as e:
            logger.warning(f'Could not load checkpoint: {e}')

        self.transform = transforms.Compose([
            transforms.Resize(256),
            transforms.CenterCrop(224),
            transforms.ToTensor(),
            transforms.Normalize(mean=(0.485, 0.456, 0.406), std=(0.229, 0.224, 0.225)),
        ])

    def preprocess(self, pil_image: Image.Image):
        """Preprocess image for model input"""
        return self.transform(pil_image)

    def predict(self, pil_image: Image.Image):
        """
        Predict with confidence threshold
        
        Returns:
            label_idx: 0=Fake, 1=Real, or -1=Uncertain
            score: Confidence score
        """
        tensor = self.preprocess(pil_image).to(self.device)
        with torch.no_grad():
            out = self.model(tensor.unsqueeze(0))
            probs = F.softmax(out, dim=1)[0]
            score, label = torch.max(probs, dim=0)
            score = float(score.item())
            idx = int(label.item())
            
            # Return uncertain if confidence below threshold
            if score < self.confidence_threshold:
                return -1, score
            
            return idx, score

    def predict_with_tensor(self, pil_image: Image.Image):
        """
        Predict and return preprocessed tensor for explainability
        
        Returns:
            label_idx: 0=Fake, 1=Real, or -1=Uncertain
            score: Confidence score
            tensor: Preprocessed image tensor
        """
        tensor = self.preprocess(pil_image).to(self.device)
        with torch.no_grad():
            out = self.model(tensor.unsqueeze(0))
            probs = F.softmax(out, dim=1)[0]
            score, label = torch.max(probs, dim=0)
            score = float(score.item())
            idx = int(label.item())
            
            # Return uncertain if confidence below threshold
            if score < self.confidence_threshold:
                return -1, score, tensor.detach().cpu()
        
        return idx, score, tensor.detach().cpu()
    
    def get_full_predictions(self, pil_image: Image.Image):
        """
        Get all class probabilities (useful for analysis)
        
        Returns:
            dict with all probabilities and top prediction
        """
        tensor = self.preprocess(pil_image).to(self.device)
        with torch.no_grad():
            out = self.model(tensor.unsqueeze(0))
            probs = F.softmax(out, dim=1)[0]
            score, label = torch.max(probs, dim=0)
            score = float(score.item())
            idx = int(label.item())
            
        return {
            'fake_prob': float(probs[0].item()),
            'real_prob': float(probs[1].item()),
            'prediction': self.class_names[idx] if idx >= 0 else 'Uncertain',
            'confidence': score,
            'meets_threshold': score >= self.confidence_threshold
        }
