import os
import argparse
from pathlib import Path
import logging

import torch
import torch.nn as nn
from torch.utils.data import DataLoader
from torchvision import transforms, datasets
import timm
from sklearn.metrics import precision_score, recall_score, f1_score, confusion_matrix

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def build_model(model_name='vit_base_patch16_224', num_classes=2, pretrained=True, device=None):
    device = device or ('cuda' if torch.cuda.is_available() else 'cpu')
    model = timm.create_model(model_name, pretrained=pretrained)
    in_features = None
    if hasattr(model, 'head'):
        in_features = model.head.in_features
        model.head = nn.Linear(in_features, num_classes)
    elif hasattr(model, 'fc'):
        in_features = model.fc.in_features
        model.fc = nn.Linear(in_features, num_classes)
    model.to(device)
    return model, device


def get_augmented_transforms(training=True):
    """Get image transforms with augmentation for training"""
    if training:
        # Strong augmentation for training to improve generalization
        transform = transforms.Compose([
            transforms.RandomResizedCrop(224, scale=(0.8, 1.0)),
            transforms.RandomHorizontalFlip(p=0.5),
            transforms.RandomVerticalFlip(p=0.2),
            transforms.RandomRotation(degrees=15),
            transforms.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.2, hue=0.1),
            transforms.RandomAffine(degrees=0, translate=(0.1, 0.1)),
            transforms.GaussianBlur(kernel_size=3, sigma=(0.1, 2.0)),
            transforms.ToTensor(),
            transforms.Normalize(mean=(0.485, 0.456, 0.406), std=(0.229, 0.224, 0.225)),
            transforms.RandomErasing(p=0.2, scale=(0.02, 0.33)),
        ])
    else:
        # No augmentation for validation
        transform = transforms.Compose([
            transforms.Resize(256),
            transforms.CenterCrop(224),
            transforms.ToTensor(),
            transforms.Normalize(mean=(0.485, 0.456, 0.406), std=(0.229, 0.224, 0.225)),
        ])
    return transform


def compute_metrics(preds, labels):
    """Compute precision, recall, and F1 score"""
    precision = precision_score(labels, preds, zero_division=0)
    recall = recall_score(labels, preds, zero_division=0)
    f1 = f1_score(labels, preds, zero_division=0)
    conf_matrix = confusion_matrix(labels, preds)
    return precision, recall, f1, conf_matrix


def train(data_dir, out_path='model_finetuned.pth', epochs=20, batch_size=32, lr=2e-4, 
          unfreeze_layers=5, early_stopping_patience=5):
    """
    Improved training function with better hyperparameters and class balancing
    
    Args:
        data_dir: Path to dataset
        out_path: Path to save model
        epochs: Number of training epochs
        batch_size: Batch size
        lr: Learning rate
        unfreeze_layers: Number of transformer blocks to unfreeze for fine-tuning
        early_stopping_patience: Number of epochs to wait before early stopping
    """
    data_dir = Path(data_dir)
    train_dir = data_dir / 'train'
    val_dir = data_dir / 'val'

    # Validate dataset structure early with a clear error message
    required = [train_dir, train_dir / 'real', train_dir / 'fake', val_dir, val_dir / 'real', val_dir / 'fake']
    missing = [str(p) for p in required if not p.exists()]
    if missing:
        logger.error('\nERROR: Dataset folders are missing. Expected the following directories:')
        for p in required:
            logger.error(f' - {p}')
        logger.error('\nPlease create the directories and place images inside.')
        logger.error('You can generate sample placeholders with `python create_sample_data.py --out data --n 100`')
        raise SystemExit(1)

    # Get transforms with augmentation
    train_transform = get_augmented_transforms(training=True)
    val_transform = get_augmented_transforms(training=False)

    train_ds = datasets.ImageFolder(str(train_dir), transform=train_transform)
    val_ds = datasets.ImageFolder(str(val_dir), transform=val_transform)

    # Check for class balance
    train_class_counts = {}
    for _, label in train_ds:
        train_class_counts[label] = train_class_counts.get(label, 0) + 1
    
    logger.info(f"Training samples: {len(train_ds)}, Validation samples: {len(val_ds)}")
    logger.info(f"Class distribution (Train): {dict(enumerate(['Fake', 'Real']))}")
    for cls_idx, count in sorted(train_class_counts.items()):
        logger.info(f"  {['Fake', 'Real'][cls_idx]}: {count}")
    
    # Apply weighted sampling for class imbalance
    from torch.utils.data import WeightedRandomSampler
    class_weight = torch.tensor([1.0 / v for v in sorted(train_class_counts.values())])
    sample_weight = class_weight[train_ds.targets]
    sampler = WeightedRandomSampler(sample_weight, len(train_ds), replacement=True)

    train_loader = DataLoader(train_ds, batch_size=batch_size, sampler=sampler, num_workers=2)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False, num_workers=2)

    model, device = build_model()
    
    # Unfreeze last N transformer blocks for better fine-tuning
    trainable_count = 0
    for name, param in model.named_parameters():
        if 'head' in name or 'fc' in name:
            param.requires_grad = True
            trainable_count += 1
        elif 'blocks' in name:
            # Extract block number and unfreeze last N blocks
            try:
                block_num = int(name.split('blocks.')[1].split('.')[0])
                total_blocks = 12  # ViT-Base has 12 blocks
                if block_num >= total_blocks - unfreeze_layers:
                    param.requires_grad = True
                    trainable_count += 1
                else:
                    param.requires_grad = False
            except:
                param.requires_grad = False
        else:
            param.requires_grad = False

    logger.info(f"Trainable parameters: {trainable_count}")

    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.AdamW(filter(lambda p: p.requires_grad, model.parameters()), 
                                   lr=lr, weight_decay=0.01)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs)

    best_val_f1 = 0.0
    patience_counter = 0
    
    for epoch in range(epochs):
        # Training phase
        model.train()
        train_loss = 0.0
        train_preds = []
        train_labels = []
        
        for imgs, labels in train_loader:
            imgs = imgs.to(device)
            labels = labels.to(device)
            optimizer.zero_grad()
            outputs = model(imgs)
            loss = criterion(outputs, labels)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
            optimizer.step()
            
            train_loss += loss.item()
            preds = outputs.argmax(dim=1)
            train_preds.extend(preds.cpu().numpy())
            train_labels.extend(labels.cpu().numpy())
        
        train_acc = sum(p == l for p, l in zip(train_preds, train_labels)) / len(train_labels)
        train_precision, train_recall, train_f1, _ = compute_metrics(train_preds, train_labels)
        train_loss /= len(train_loader)

        # Validation phase
        model.eval()
        val_loss = 0.0
        val_preds = []
        val_labels = []
        
        with torch.no_grad():
            for imgs, labels in val_loader:
                imgs = imgs.to(device)
                labels = labels.to(device)
                outputs = model(imgs)
                loss = criterion(outputs, labels)
                val_loss += loss.item()
                
                preds = outputs.argmax(dim=1)
                val_preds.extend(preds.cpu().numpy())
                val_labels.extend(labels.cpu().numpy())
        
        val_acc = sum(p == l for p, l in zip(val_preds, val_labels)) / len(val_labels)
        val_precision, val_recall, val_f1, conf_matrix = compute_metrics(val_preds, val_labels)
        val_loss /= len(val_loader)
        
        logger.info(
            f'Epoch {epoch+1}/{epochs} | '
            f'Train Loss: {train_loss:.4f}, Acc: {train_acc:.4f}, F1: {train_f1:.4f} | '
            f'Val Loss: {val_loss:.4f}, Acc: {val_acc:.4f}, F1: {val_f1:.4f} | '
            f'Precision: {val_precision:.4f}, Recall: {val_recall:.4f}'
        )
        
        logger.info(f'Confusion Matrix:\n{conf_matrix}')
        
        # Save best model based on F1 score
        if val_f1 > best_val_f1:
            best_val_f1 = val_f1
            patience_counter = 0
            torch.save({
                'model_state': model.state_dict(),
                'epoch': epoch,
                'best_f1': best_val_f1,
                'metrics': {
                    'train_acc': train_acc,
                    'val_acc': val_acc,
                    'val_f1': val_f1,
                    'val_precision': val_precision,
                    'val_recall': val_recall
                }
            }, out_path)
            logger.info(f'✓ Saved best model (F1: {best_val_f1:.4f}) to {out_path}')
        else:
            patience_counter += 1
            if patience_counter >= early_stopping_patience:
                logger.info(f'Early stopping triggered after {epoch+1} epochs')
                break
        
        scheduler.step()
    
    logger.info(f'Training completed. Best F1 score: {best_val_f1:.4f}')


def main():
    parser = argparse.ArgumentParser(description='Train deepfake detection model')
    parser.add_argument('--data', required=True, help='data directory with train/val subfolders')
    parser.add_argument('--out', default='model_finetuned.pth', help='output model path')
    parser.add_argument('--epochs', type=int, default=20, help='number of epochs')
    parser.add_argument('--batch', type=int, default=32, help='batch size')
    parser.add_argument('--lr', type=float, default=2e-4, help='learning rate')
    parser.add_argument('--unfreeze-layers', type=int, default=5, help='number of transformer blocks to unfreeze')
    parser.add_argument('--patience', type=int, default=5, help='early stopping patience')
    args = parser.parse_args()
    
    train(args.data, out_path=args.out, epochs=args.epochs, batch_size=args.batch, 
          lr=args.lr, unfreeze_layers=args.unfreeze_layers, early_stopping_patience=args.patience)


if __name__ == '__main__':
    main()
