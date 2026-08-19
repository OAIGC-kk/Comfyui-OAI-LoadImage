# -*- coding: utf-8 -*-
"""OAI 可选音频加载节点。

与 OAILoadVideo 的"不使用视频"占位符机制对称：
- audio 选"不使用音频"时输出 None，下游 MiniMaxH3AudioConditioningT8 会跳过该槽位；
- 选择音频文件时按 ComfyUI 原生 LoadAudio 的方式解码，输出格式一致：
  {"waveform": (1, C, T), "sample_rate": sr}；
- 不修改 ComfyUI 原生源码，解码复用 comfy_extras.nodes_audio 的 load()（PyAV）。

注意：本包作为仓库子包存在，前端扩展 (web/oai_audio_upload.js) 由仓库根
__init__.py 的 WEB_DIRECTORY 声明提供，这里不再声明。
"""

import os

import folder_paths

NO_AUDIO = "不使用音频"


class OAILoadAudio:
    """可选音频加载：空值安全，专为 MiniMaxH3AudioConditioningT8 的 drive_audio 槽位设计。"""

    @classmethod
    def INPUT_TYPES(s):
        input_dir = folder_paths.get_input_directory()
        os.makedirs(input_dir, exist_ok=True)
        files = folder_paths.filter_files_content_types(os.listdir(input_dir), ["audio", "video"])
        return {
            "required": {
                # audio_upload 让前端节点可直接拖拽上传音频到 input 目录
                "audio": ([NO_AUDIO] + sorted(files), {"audio_upload": True}),
            }
        }

    RETURN_TYPES = ("AUDIO",)
    RETURN_NAMES = ("audio",)
    FUNCTION = "load_audio"
    CATEGORY = "OAI/loaders"

    def load_audio(self, audio):
        if audio in (NO_AUDIO, "None", "", None):
            return (None,)
        # 复用 ComfyUI 原生解码 (PyAV)，保证与原生 LoadAudio 输出格式一致
        from comfy_extras.nodes_audio import load

        audio_path = folder_paths.get_annotated_filepath(audio)
        waveform, sample_rate = load(audio_path)
        return ({"waveform": waveform.unsqueeze(0), "sample_rate": sample_rate},)


NODE_CLASS_MAPPINGS = {"OAILoadAudio": OAILoadAudio}
NODE_DISPLAY_NAME_MAPPINGS = {"OAILoadAudio": "OAI 音频加载组件"}
