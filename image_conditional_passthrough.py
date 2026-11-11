import os
import math
import torch
import numpy as np
from PIL import Image
import folder_paths
import base64
from io import BytesIO
import requests

NO_IMAGE = "不使用图片"

# 第一步缩放方式互斥，只生效选中的那一项；对齐到倍数 (multiple) 在其后独立执行
RESIZE_MODES = ["按最长边限制", "按倍数缩放", "按总像素缩放", "保持原尺寸"]
MODE_MAX_SIZE = RESIZE_MODES[0]
MODE_BY_FACTOR = RESIZE_MODES[1]
MODE_TOTAL_PIXELS = RESIZE_MODES[2]
MODE_NONE = RESIZE_MODES[3]

# 与原生 ImageScaleBy 一致: 采样方式与缩放倍数范围
UPSCALE_METHODS = ["nearest-exact", "bilinear", "area", "bicubic", "lanczos"]
MAX_SIZE_CONFIG = {"default": 1024, "min": 0, "max": 8192, "step": 8}
SCALE_BY_CONFIG = {"default": 1.0, "min": 0.01, "max": 8.0, "step": 0.01}
MEGAPIXELS_CONFIG = {"default": 1.0, "min": 0.01, "max": 16.0, "step": 0.01}
# 0 = 不对齐
MULTIPLE_CONFIG = {"default": 0, "min": 0, "max": 1024, "step": 1}


def target_size(width, height, mode, max_size, scale_by, megapixels):
    """第一步缩放的目标尺寸；None 表示这一步不需要缩放。"""
    if mode == MODE_MAX_SIZE:
        if not max_size or max_size <= 0:
            return None
        longest = max(width, height)
        if longest <= max_size:
            return None
        scale = max_size / longest
    elif mode == MODE_BY_FACTOR:
        scale = 1.0 if scale_by is None else scale_by
        if abs(scale - 1.0) < 1e-6:
            return None
    elif mode == MODE_TOTAL_PIXELS:
        total = int((megapixels or 0) * 1024 * 1024)
        if total <= 0:
            return None
        scale = math.sqrt(total / float(width * height))
    else:
        return None
    new_width = max(1, round(width * scale))
    new_height = max(1, round(height * scale))
    if (new_width, new_height) == (width, height):
        return None
    return new_width, new_height


def multiple_plan(width, height, multiple):
    """对齐倍数的 (目标宽, 目标高, 覆盖宽, 覆盖高)；None 表示无需处理。

    等比放大到能覆盖目标区域后居中裁剪，保证宽高都是 multiple 的整数倍。
    与原生 Resize Image/Mask 的 scale to multiple 行为一致。
    """
    if not multiple or multiple <= 1:
        return None
    target_width = (width // multiple) * multiple
    target_height = (height // multiple) * multiple
    if target_width == 0 or target_height == 0:
        return None
    if (target_width, target_height) == (width, height):
        return None
    scale = max(target_width / width, target_height / height)
    cover_width = max(target_width, math.ceil(width * scale))
    cover_height = max(target_height, math.ceil(height * scale))
    return target_width, target_height, cover_width, cover_height


class OAILoadImage:
    @classmethod
    def INPUT_TYPES(cls):
        input_dir = folder_paths.get_input_directory()
        files = [f for f in os.listdir(input_dir) if os.path.isfile(os.path.join(input_dir, f)) and f.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".bmp"))]
        files = [NO_IMAGE] + sorted(files)
        return {
            "required": {
                "image": (files, {"image_upload": True}),
                "resize_mode": (RESIZE_MODES, {"default": MODE_MAX_SIZE}),
                "max_size": ("INT", MAX_SIZE_CONFIG),
                "scale_by": ("FLOAT", SCALE_BY_CONFIG),
                "megapixels": ("FLOAT", MEGAPIXELS_CONFIG),
                "multiple": ("INT", MULTIPLE_CONFIG),
                "upscale_method": (UPSCALE_METHODS, {"default": "lanczos"}),
            },
        }


    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("image",)
    FUNCTION = "load_image"
    CATEGORY = "image"


    def load_image(self, image, resize_mode=MODE_MAX_SIZE, max_size=1024, scale_by=1.0,
                   megapixels=1.0, multiple=0, upscale_method="lanczos"):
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
            image = self._scale(image, resize_mode, max_size, scale_by, megapixels, multiple, upscale_method)
            return (image,)
        except Exception as e:
            print(f"Error loading image: {e}")
            return (None,)


    @staticmethod
    def _scale(image, resize_mode, max_size, scale_by, megapixels, multiple, upscale_method):
        """先按 resize_mode 缩放，再按 multiple 对齐；两步互不影响。"""
        size = target_size(int(image.shape[2]), int(image.shape[1]),
                           resize_mode, max_size, scale_by, megapixels)
        if size is not None:
            import comfy.utils
            samples = comfy.utils.common_upscale(
                image.movedim(-1, 1), size[0], size[1], upscale_method, "disabled")
            image = samples.movedim(1, -1)
        plan = multiple_plan(int(image.shape[2]), int(image.shape[1]), multiple)
        if plan is None:
            return image
        target_width, target_height, cover_width, cover_height = plan
        import comfy.utils
        samples = comfy.utils.common_upscale(
            image.movedim(-1, 1), cover_width, cover_height, upscale_method, "disabled")
        x0 = (samples.shape[-1] - target_width) // 2
        y0 = (samples.shape[-2] - target_height) // 2
        return samples[..., y0:y0 + target_height, x0:x0 + target_width].movedim(1, -1)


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
