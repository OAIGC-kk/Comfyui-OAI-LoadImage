import os
import torch
import numpy as np
from PIL import Image
import folder_paths
import base64
from io import BytesIO
import requests

NO_IMAGE = "不使用图片"

# 缩放方式二选一：按倍数 / 按最长边上限
RESIZE_MODES = ["按倍数缩放", "按最长边限制"]
MODE_BY_FACTOR = RESIZE_MODES[0]
MODE_BY_MAX_SIZE = RESIZE_MODES[1]

# 与原生 ImageScaleBy 一致: 采样方式与缩放倍数范围
UPSCALE_METHODS = ["nearest-exact", "bilinear", "area", "bicubic", "lanczos"]
SCALE_BY_CONFIG = {"default": 1.0, "min": 0.01, "max": 8.0, "step": 0.01}
MAX_SIZE_CONFIG = {"default": 1024, "min": 0, "max": 8192, "step": 8}


def target_size(width, height, mode, scale_by, max_size):
    """按选定方式算目标尺寸；无变化时返回原尺寸。

    "按倍数缩放"   : 直接乘以倍数。
    "按最长边限制" : 超过上限才等比压缩，未超过原样传递。
    """
    new_width, new_height = float(width), float(height)
    if mode == MODE_BY_MAX_SIZE:
        if max_size and max_size > 0:
            longest = max(new_width, new_height)
            if longest > max_size:
                shrink = max_size / longest
                new_width *= shrink
                new_height *= shrink
    elif scale_by is not None and abs(scale_by - 1.0) >= 1e-6:
        new_width *= scale_by
        new_height *= scale_by
    return max(1, round(new_width)), max(1, round(new_height))


class OAILoadImage:
    @classmethod
    def INPUT_TYPES(cls):
        input_dir = folder_paths.get_input_directory()
        files = [f for f in os.listdir(input_dir) if os.path.isfile(os.path.join(input_dir, f)) and f.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".bmp"))]
        files = [NO_IMAGE] + sorted(files)
        return {
            "required": {
                "image": (files, {"image_upload": True}),
                "resize_mode": (RESIZE_MODES, {"default": MODE_BY_MAX_SIZE}),
                "max_size": ("INT", MAX_SIZE_CONFIG),
                "scale_by": ("FLOAT", SCALE_BY_CONFIG),
                "upscale_method": (UPSCALE_METHODS, {"default": "lanczos"}),
            },
        }


    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("image",)
    FUNCTION = "load_image"
    CATEGORY = "image"


    def load_image(self, image, resize_mode=MODE_BY_MAX_SIZE, max_size=1024,
                   scale_by=1.0, upscale_method="lanczos"):
        if image in (NO_IMAGE, "None", "", None):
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
            image = self._scale(image, resize_mode, max_size, scale_by, upscale_method)
            return (image,)
        except Exception as e:
            print(f"Error loading image: {e}")
            return (None,)


    @staticmethod
    def _scale(image, resize_mode, max_size, scale_by, upscale_method):
        height, width = int(image.shape[1]), int(image.shape[2])
        new_width, new_height = target_size(width, height, resize_mode, scale_by, max_size)
        if (new_width, new_height) == (width, height):
            return image
        import comfy.utils
        samples = image.movedim(-1, 1)
        samples = comfy.utils.common_upscale(samples, new_width, new_height, upscale_method, "disabled")
        return samples.movedim(1, -1)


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
