from .image_conditional_passthrough import OAILoadImage

NODE_CLASS_MAPPINGS = {
    "OAILoadImage": OAILoadImage
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "OAILoadImage": "OAI 图像加载组件"
}

__version__ = "1.0.0" 