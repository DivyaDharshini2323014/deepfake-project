from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import argparse
import io
import urllib.request
import random
import time


def download_face_image(path, cls, seed=None):
    """Download face images with retries"""
    if cls == 'real':
        # Real faces from various sources
        urls = [
            f"https://loremflickr.com/224/224/face?random={seed or random.randint(1, 1000)}",
            f"https://picsum.photos/224/224?random={seed or random.randint(1, 1000)}"
        ]
    else:
        # AI-generated faces
        urls = [
            "https://thispersondoesnotexist.com/image",
            f"https://api.unsplash.com/photos/random?w=224&h=224&client_id=dummy"
        ]
    
    for url in urls:
        try:
            with urllib.request.urlopen(url, timeout=10) as resp:
                data = resp.read()
            img = Image.open(io.BytesIO(data))
            img = img.convert('RGB')
            if img.size != (224, 224):
                img = img.resize((224, 224), Image.Resampling.LANCZOS)
            img.save(path)
            return True
        except Exception as e:
            continue
    return False


def make_synthetic_image(path, cls, idx):
    """Create realistic synthetic training images"""
    random.seed(idx)
    
    if cls == 'real':
        # Create realistic face-like patterns (skin tones)
        colors = [
            (255, 200, 150),  # Light skin
            (220, 170, 120),  # Medium skin
            (180, 130, 90),   # Dark skin
            (200, 160, 130),  # Tan skin
        ]
        base_color = random.choice(colors)
    else:
        # Create obviously different patterns for fake
        colors = [
            (100, 200, 255),  # Blue tint
            (255, 100, 200),  # Magenta tint
            (150, 255, 100),  # Green tint
            (255, 200, 100),  # Orange tint
        ]
        base_color = random.choice(colors)
    
    # Create base image
    img = Image.new('RGB', (224, 224), color=tuple(int(c * 0.8) for c in base_color))
    
    # Add gradient
    gradient = Image.new('RGB', (224, 224))
    pixels = gradient.load()
    for y in range(224):
        for x in range(224):
            ratio = (x + y) / (224 + 224)
            pixels[x, y] = tuple(int(c * (1 - ratio * 0.3)) for c in base_color)
    
    # Blend
    img = Image.blend(img, gradient, 0.5)
    
    # Add some texture/noise
    for _ in range(500):
        x = random.randint(0, 223)
        y = random.randint(0, 223)
        size = random.randint(3, 15)
        color = (
            int(base_color[0] + random.randint(-30, 30)),
            int(base_color[1] + random.randint(-30, 30)),
            int(base_color[2] + random.randint(-30, 30))
        )
        draw = ImageDraw.Draw(img)
        draw.ellipse([x, y, x+size, y+size], fill=color)
    
    # Add blur
    img = img.filter(ImageFilter.GaussianBlur(radius=2))
    
    # Add text label
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.load_default()
    except:
        font = None
    
    label_text = f'{"REAL" if cls == "real" else "FAKE"} #{idx+1}'
    draw.text((20, 100), label_text, fill=(50, 50, 50), font=font)
    
    img.save(path)


def create_sample(out_dir, n=50):
    """Create sample dataset"""
    out = Path(out_dir)
    total_created = 0
    
    print(f"\n🔄 Creating sample dataset with {n} images per class per split...")
    print(f"📁 Output directory: {out}\n")
    
    for split in ['train', 'val']:
        for cls in ['real', 'fake']:
            d = out / split / cls
            d.mkdir(parents=True, exist_ok=True)
            
            for i in range(n):
                path = d / f'{cls}_{i+1:04d}.jpg'
                
                # Use synthetic images by default (faster and more reliable)
                make_synthetic_image(path, cls, i)
                
                total_created += 1
                progress = f"[{split}:{cls}] {i+1}/{n}"
                print(f"✓ {progress}", end='\r')
                time.sleep(0.02)  # Small delay
    
    print(f"\n\n✅ Sample data created successfully!")
    print(f"📊 Total images created: {total_created}")
    print(f"📁 Train: {n*2} images (Real: {n}, Fake: {n})")
    print(f"📁 Val: {n*2} images (Real: {n}, Fake: {n})")
    print(f"\n💡 These are synthetic training images.")
    print(f"   For production, use real deepfake datasets:")
    print(f"   - FaceForensics++ (https://github.com/ondyari/FaceForensics)")
    print(f"   - DFDC (https://www.kaggle.com/c/deepfake-detection-challenge)")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Create sample deepfake detection dataset')
    parser.add_argument('--out', default='data', help='output data directory')
    parser.add_argument('--n', type=int, default=50, help='images per class per split (default: 50)')
    args = parser.parse_args()
    create_sample(args.out, n=args.n)
