import os
import torch
import numpy as np
from PIL import Image
import folder_paths
import base64
from io import BytesIO
import requests

class OAILoadImage:
    @classmethod
    def INPUT_TYPES(cls):
        input_dir = folder_paths.get_input_directory()
        files = [f for f in os.listdir(input_dir) if os.path.isfile(os.path.join(input_dir, f)) and f.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".bmp"))]
        files = ["不使用图片"] + sorted(files)
        return {
            "required": {
                "image": (files, {"image_upload": True}),
            },
        }


    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("image",)
    FUNCTION = "load_image"
    CATEGORY = "image"


    def load_image(self, image):
        if image == "不使用图片" or image is None or image == "":
            return (None,)
        
        try:    
            image_path = folder_paths.get_annotated_filepath(image)
            if not os.path.exists(image_path):
                print(f"Image file not found: {image_path}")
                return (None,)
                
            i = Image.open(image_path)
            i = i.convert("RGB")
            image = np.array(i).astype(np.float32) / 255.0
            image = torch.from_numpy(image)[None,]
            return (image,)
        except Exception as e:
            print(f"Error loading image: {e}")
            return (None,)


    def tensor_to_base64(self, image_tensor):
        """Convert image tensor to base64 string"""
        try:
            # Convert tensor to PIL Image
            # Assuming tensor is in [1, H, W, C] format with values in [0, 1]
            image_array = (image_tensor[0].cpu().numpy() * 255).astype(np.uint8)
            image = Image.fromarray(image_array)
            
            # Convert PIL Image to base64
            buffered = BytesIO()
            image.save(buffered, format="PNG")
            base64_str = base64.b64encode(buffered.getvalue()).decode("utf-8")
            return base64_str
        except Exception as e:
            print(f"Tensor conversion failed: {str(e)}")
            return None


    def url_to_base64(self, image_url):
        """Convert image URL to base64 string"""
        try:
            response = requests.get(image_url)
            if response.status_code != 200:
                raise Exception(f"Failed to download image: {response.status_code}")
            
            image_binary = response.content
            base64_str = base64.b64encode(image_binary).decode("utf-8")
            return base64_str
        except Exception as e:
            print(f"Image conversion failed: {str(e)}")
            return None
