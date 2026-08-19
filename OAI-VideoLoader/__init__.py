# -*- coding: utf-8 -*-
"""OAI 可选视频加载节点。

与 OAILoadImage 的"不使用图片"占位符机制对称：
- video 选"不使用视频"时输出 (None, None)，下游 MiniMaxH3AudioConditioningT8 会跳过该槽位；
- 选择视频文件时按 force_rate(默认 24fps) 解码输出帧 batch 与音轨，
  分别接 T8 的 ref_videos 与 ref_video_audios；
- 视频无音轨时音轨输出 None，避免 T8 的 empty 音频校验报错。

解码复用 ComfyUI-VideoHelperSuite 的 load_video()，因此依赖 VHS 已安装。
"""

import os
import sys

import folder_paths

NO_VIDEO = "不使用视频"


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
            }
        }

    RETURN_TYPES = ("IMAGE", "AUDIO")
    RETURN_NAMES = ("frames", "audio")
    FUNCTION = "load_video"
    CATEGORY = "OAI/loaders"

    def load_video(self, video, force_rate, frame_load_cap, select_every_nth):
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
        images, _frame_count, audio, _video_info = vhs_load_video(
            video=video,
            force_rate=force_rate,
            custom_width=0,
            custom_height=0,
            frame_load_cap=frame_load_cap,
            skip_first_frames=0,
            select_every_nth=select_every_nth,
        )
        # VHS 在视频无音轨时会产出 (1,2,0) 的空波形，T8 会因空音频报错，这里转为 None
        try:
            if audio is None or audio["waveform"].shape[2] < 1:
                audio = None
        except Exception:
            audio = None
        return (images, audio)


NODE_CLASS_MAPPINGS = {"OAILoadVideo": OAILoadVideo}
NODE_DISPLAY_NAME_MAPPINGS = {"OAILoadVideo": "OAI 视频加载组件"}
