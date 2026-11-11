# -*- coding: utf-8 -*-
"""OAI 可选视频加载节点。

与 OAILoadImage 的"不使用图片"占位符机制对称：
- video 选"不使用视频"时输出 (None, None)，下游 MiniMaxH3AudioConditioningT8 会跳过该槽位；
- 选择视频文件时按 force_rate(默认 24fps) 解码输出帧 batch 与音轨，
  分别接 T8 的 ref_videos 与 ref_video_audios；
- 视频无音轨时音轨输出 None，避免 T8 的 empty 音频校验报错。

解码复用 ComfyUI-VideoHelperSuite 的 load_video()，因此依赖 VHS 已安装。
"""

import math
import os
import sys

import folder_paths

NO_VIDEO = "不使用视频"

RESIZE_MODES = ["按最长边限制", "按倍数缩放", "按总像素缩放", "保持原尺寸"]
MODE_MAX_SIZE = RESIZE_MODES[0]
MODE_BY_FACTOR = RESIZE_MODES[1]
MODE_TOTAL_PIXELS = RESIZE_MODES[2]
MODE_NONE = RESIZE_MODES[3]


def _probe_size(video):
    import cv2
    cap = cv2.VideoCapture(video)
    try:
        if not cap.isOpened():
            return 0, 0
        return int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    finally:
        cap.release()


def _scale_for(width, height, resize_mode, max_size, scale_by, megapixels):
    """第一步缩放的比例；None 表示不需要缩放。"""
    if resize_mode == MODE_MAX_SIZE:
        if not max_size or max_size <= 0:
            return None
        longest = max(width, height)
        if longest <= max_size:
            return None
        return max_size / longest
    if resize_mode == MODE_BY_FACTOR:
        scale = 1.0 if scale_by is None else scale_by
        return None if abs(scale - 1.0) < 1e-6 else scale
    if resize_mode == MODE_TOTAL_PIXELS:
        total = int((megapixels or 0) * 1024 * 1024)
        if total <= 0:
            return None
        return math.sqrt(total / float(width * height))
    return None


def _multiple_plan(width, height, multiple):
    """对齐倍数的 (目标宽, 目标高, 覆盖宽)；None 表示无需处理。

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
    return target_width, target_height, cover_width


def _decode_plan(video, resize_mode, max_size, scale_by, megapixels, multiple):
    """解码用的目标宽度 + 需要居中裁剪到的 (宽, 高)；宽度 0 表示原始尺寸。

    第一步按 resize_mode 缩放，第二步按 multiple 对齐，两步叠加。
    """
    if resize_mode == MODE_MAX_SIZE:
        if not max_size or max_size <= 0:
            resize_mode = MODE_NONE
    elif resize_mode == MODE_BY_FACTOR:
        if scale_by is None or abs(scale_by - 1.0) < 1e-6:
            resize_mode = MODE_NONE
    elif resize_mode == MODE_TOTAL_PIXELS:
        if not megapixels or megapixels <= 0:
            resize_mode = MODE_NONE

    if resize_mode == MODE_NONE and not multiple:
        return 0, None

    width, height = _probe_size(video)
    if width <= 0 or height <= 0:
        print(f"Cannot probe video size, skip scaling: {video}")
        return 0, None

    # 第一步：按选定方式缩放
    if resize_mode == MODE_NONE:
        scaled_width, scaled_height = width, height
    else:
        scale = _scale_for(width, height, resize_mode, max_size, scale_by, megapixels)
        scaled_width = max(1, round(width * scale))
        scaled_height = max(1, round(height * scale))

    # 第二步：对齐到倍数（基于第一步结果）
    if not multiple or multiple <= 1:
        if abs(scaled_width - width) < 1:
            return 0, None
        return min(8192, scaled_width), None

    plan = _multiple_plan(scaled_width, scaled_height, multiple)
    if plan is None:
        if abs(scaled_width - width) < 1:
            return 0, None
        return min(8192, scaled_width), None
    target_width, target_height, cover_width = plan
    return min(8192, max(1, cover_width)), (target_width, target_height)


def _center_crop(images, target):
    target_width, target_height = target
    height, width = int(images.shape[1]), int(images.shape[2])
    if width < target_width or height < target_height:
        return images
    if (width, height) == (target_width, target_height):
        return images
    x0 = (width - target_width) // 2
    y0 = (height - target_height) // 2
    return images[:, y0:y0 + target_height, x0:x0 + target_width, :]


def _register_vhs_alias():
    """注册 VHS 包的顶层导入别名。

    ComfyUI 0.30 加载 custom node 时不再把节点目录加入 sys.path，
    VHS 内部用相对导入，包被注册为 "<custom_nodes路径>.videohelpersuite"，
    顶层 "videohelpersuite" 无法导入。这里扫描 sys.modules 注册别名，
    复用已加载的模块（旧版 ComfyUI 顶层名可用时无需此步）。
    """
    for name, mod in sys.modules.items():
        if name.endswith(".videohelpersuite") and hasattr(mod, "__path__"):
            sys.modules.setdefault("videohelpersuite", mod)
            for sub in ("load_video_nodes", "utils"):
                full = name + "." + sub
                if full in sys.modules:
                    sys.modules.setdefault("videohelpersuite." + sub, sys.modules[full])
            return True
    return False


class OAILoadVideo:
    """可选视频加载：空值安全，专为 MiniMaxH3AudioConditioningT8 参考视频槽位设计。"""

    @classmethod
    def INPUT_TYPES(s):
        input_dir = folder_paths.get_input_directory()
        files = folder_paths.filter_files_content_types(os.listdir(input_dir), ["video"])
        return {
            "required": {
                # video_upload 让前端 WidgetSelect 渲染上传按钮 (与原生 LoadVideo 一致)
                "video": ([NO_VIDEO] + sorted(files), {"video_upload": True}),
                "force_rate": ("INT", {"default": 24, "min": 0, "max": 60}),
                "frame_load_cap": ("INT", {"default": 360, "min": 0, "max": 10000}),
                "select_every_nth": ("INT", {"default": 1, "min": 1, "max": 12}),
                # 缩放方式互斥，只生效选中的那一项；multiple 在其后独立叠加
                "resize_mode": (RESIZE_MODES, {"default": MODE_MAX_SIZE}),
                "max_size": ("INT", {"default": 1024, "min": 0, "max": 8192, "step": 8}),
                "scale_by": ("FLOAT", {"default": 1.0, "min": 0.01, "max": 8.0, "step": 0.01}),
                "megapixels": ("FLOAT", {"default": 1.0, "min": 0.01, "max": 16.0, "step": 0.01}),
                # 0 = 不对齐；非 0 时把缩放后的宽高等比放大并居中裁剪到该倍数的整数倍
                "multiple": ("INT", {"default": 0, "min": 0, "max": 1024, "step": 1}),
            }
        }

    RETURN_TYPES = ("IMAGE", "AUDIO")
    RETURN_NAMES = ("frames", "audio")
    FUNCTION = "load_video"
    CATEGORY = "OAI/loaders"

    def load_video(self, video, force_rate, frame_load_cap, select_every_nth,
                   resize_mode=MODE_MAX_SIZE, max_size=1024, scale_by=1.0,
                   megapixels=1.0, multiple=0):
        if video in (NO_VIDEO, "None", "", None):
            return (None, None)
        # 延迟导入：ComfyUI 按目录逐个加载 custom_nodes，
        # 本包导入时 ComfyUI-VideoHelperSuite 可能尚未进入 sys.path
        try:
            from videohelpersuite.load_video_nodes import load_video as vhs_load_video
            from videohelpersuite.utils import strip_path
        except ModuleNotFoundError:
            # ComfyUI 0.30: VHS 注册名带 custom_nodes 路径前缀，注册顶层别名后重试
            if not _register_vhs_alias():
                raise RuntimeError(
                    "OAI 视频加载组件依赖 ComfyUI-VideoHelperSuite (VHS) 节点，"
                    "请确认已安装")
            from videohelpersuite.load_video_nodes import load_video as vhs_load_video
            from videohelpersuite.utils import strip_path

        video = folder_paths.get_annotated_filepath(strip_path(video))
        custom_width, crop_target = _decode_plan(
            video, resize_mode, max_size, scale_by, megapixels, multiple)
        images, _frame_count, audio, _video_info = vhs_load_video(
            video=video,
            force_rate=force_rate,
            custom_width=custom_width,
            custom_height=0,
            frame_load_cap=frame_load_cap,
            skip_first_frames=0,
            select_every_nth=select_every_nth,
        )
        if crop_target is not None:
            images = _center_crop(images, crop_target)
        # VHS 在视频无音轨时会产出 (1,2,0) 的空波形，T8 会因空音频报错，这里转为 None
        try:
            if audio is None or audio["waveform"].shape[2] < 1:
                audio = None
        except Exception:
            audio = None
        return (images, audio)


NODE_CLASS_MAPPINGS = {"OAILoadVideo": OAILoadVideo}
NODE_DISPLAY_NAME_MAPPINGS = {"OAILoadVideo": "OAI 视频加载组件"}
