import importlib.util
import os

from .image_conditional_passthrough import OAILoadImage

# 前端扩展目录 (audio_upload 需要 audioUI 预览控件的前端修复)
WEB_DIRECTORY = "./web"


def _load_sub_node_packages():
    """动态加载子目录节点包。

    子目录名 (OAI-VideoLoader / OAI-AudioLoader) 含连字符，不是合法
    Python 模块名，无法用常规 import 导入，这里按文件路径逐个加载。
    """
    base = os.path.dirname(__file__)
    mappings, display = {}, {}
    for sub in ("OAI-VideoLoader", "OAI-AudioLoader"):
        init_path = os.path.join(base, sub, "__init__.py")
        spec = importlib.util.spec_from_file_location(sub, init_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mappings.update(mod.NODE_CLASS_MAPPINGS)
        display.update(mod.NODE_DISPLAY_NAME_MAPPINGS)
    return mappings, display


_SUB_MAPPINGS, _SUB_DISPLAY = _load_sub_node_packages()

NODE_CLASS_MAPPINGS = {"OAILoadImage": OAILoadImage, **_SUB_MAPPINGS}

NODE_DISPLAY_NAME_MAPPINGS = {"OAILoadImage": "OAI 图像加载组件", **_SUB_DISPLAY}

__version__ = "1.2.0"
