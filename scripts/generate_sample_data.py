#!/usr/bin/env python3
"""Generate sample synthetic images for demo."""

import sys
import os
import numpy as np
from PIL import Image, ImageDraw
import random

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config import settings

def generate_colored_rectangle(width=224, height=224):
    """Generate a colored rectangle image."""
    # Random background color
    bg_color = (
        random.randint(50, 200),
        random.randint(50, 200),
        random.randint(50, 200)
    )
    
    # Create image
    image = Image.new('RGB', (width, height), bg_color)
    draw = ImageDraw.Draw(image)
    
    # Add some geometric shapes
    num_shapes = random.randint(1, 3)
    
    for _ in range(num_shapes):
        shape_type = random.choice(['rectangle', 'ellipse'])
        
        # Random position and size
        x1 = random.randint(0, width // 2)
        y1 = random.randint(0, height // 2)
        x2 = random.randint(x1 + 20, width)
        y2 = random.randint(y1 + 20, height)
        
        # Random color
        color = (
            random.randint(0, 255),
            random.randint(0, 255),
            random.randint(0, 255)
        )
        
        if shape_type == 'rectangle':
            draw.rectangle([x1, y1, x2, y2], fill=color)
        else:
            draw.ellipse([x1, y1, x2, y2], fill=color)
    
    return image

def generate_sample_images(num_images=100, output_dir=None):
    """Generate sample images with different categories."""
    if output_dir is None:
        output_dir = os.path.join(settings.DATA_PATH, "sample_images")
    
    os.makedirs(output_dir, exist_ok=True)
    
    categories = [
        "red_rectangle", "blue_rectangle", "green_rectangle",
        "yellow_circle", "purple_circle", "orange_circle",
        "mixed_shapes", "simple_pattern"
    ]
    
    print(f"Generating {num_images} sample images in {output_dir}...")
    
    for i in range(num_images):
        category = random.choice(categories)
        
        # Generate image based on category
        if "red" in category:
            image = Image.new('RGB', (224, 224), (200, 50, 50))
        elif "blue" in category:
            image = Image.new('RGB', (224, 224), (50, 50, 200))
        elif "green" in category:
            image = Image.new('RGB', (224, 224), (50, 200, 50))
        elif "yellow" in category:
            image = Image.new('RGB', (224, 224), (200, 200, 50))
        elif "purple" in category:
            image = Image.new('RGB', (224, 224), (150, 50, 150))
        elif "orange" in category:
            image = Image.new('RGB', (224, 224), (200, 150, 50))
        else:
            image = generate_colored_rectangle()
        
        # Add some noise for variety
        if random.random() > 0.5:
            draw = ImageDraw.Draw(image)
            for _ in range(random.randint(5, 15)):
                x = random.randint(0, 223)
                y = random.randint(0, 223)
                color = (
                    random.randint(0, 255),
                    random.randint(0, 255),
                    random.randint(0, 255)
                )
                draw.point((x, y), fill=color)
        
        # Save image
        filename = f"sample_{i:03d}_{category}.png"
        filepath = os.path.join(output_dir, filename)
        image.save(filepath)
        
        if (i + 1) % 10 == 0:
            print(f"Generated {i + 1}/{num_images} images...")
    
    print(f"✅ Generated {num_images} sample images!")
    return output_dir

def main():
    """Generate sample data for demo."""
    print("Generating sample data for demo...")
    
    try:
        # Generate sample images
        output_dir = generate_sample_images(100)
        
        print(f"\n📁 Sample images saved to: {output_dir}")
        print("\n🚀 Next steps:")
        print("1. Start the application: docker-compose up")
        print("2. Open Streamlit UI: http://localhost:8501")
        print("3. Login with: admin@example.com / admin123")
        print("4. Create a dataset and upload the sample images")
        
    except Exception as e:
        print(f"❌ Error generating sample data: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()