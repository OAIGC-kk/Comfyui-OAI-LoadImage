# Comfyui-OAI-LoadImage

OAI 系列媒体加载节点集合（ComfyUI 自定义节点），全部为空值安全设计：
不选任何文件提交不会报错，输出 None 让下游节点跳过对应槽位。

## 节点列表

| 节点 | 类名 | 输出 | 说明 |
|---|---|---|---|
| OAI 图像加载组件 | OAILoadImage | IMAGE | "不使用图片"占位符 + 图片上传按钮 |
| OAI 视频加载组件 | OAILoadVideo | IMAGE, AUDIO | "不使用视频"占位符 + 视频上传按钮；视频无音轨时 audio 输出 None |
| OAI 音频加载组件 | OAILoadAudio | AUDIO | "不使用音频"占位符 + 音频上传按钮 |

分类：`OAI/loaders`

## 安装

1. 克隆本仓库到 `ComfyUI/custom_nodes/` 目录：

   ```bash
   git clone https://github.com/OAIGC-kk/Comfyui-OAI-LoadImage.git
   ```

2. 安装依赖（图像节点需要）：

   ```bash
   pip install -r requirements.txt
   ```

3. 重启 ComfyUI。

## 依赖说明

- **OAI 视频加载组件**：解码复用 [ComfyUI-VideoHelperSuite (VHS)](https://github.com/Kosinkadink/ComfyUI-VideoHelperSuite) 的 `load_video()`，**必须安装 VHS**；已兼容 ComfyUI 0.30+ 的模块加载机制。
- **OAI 音频加载组件**：解码复用 ComfyUI 原生 `comfy_extras.nodes_audio.load()`（PyAV），需 ComfyUI ≥ 0.30。
- **OAI 图像加载组件**：依赖 `requests` / `Pillow` / `numpy` / `torch`（见 requirements.txt）。

## 上传按钮说明

- 视频/图片上传按钮由前端原生 WidgetSelect 组件支持（`video_upload` / `image_upload` 配置）。
- 音频上传按钮需要前端扩展：本仓库 `web/oai_audio_upload.js` 会为 OAILoadAudio 注入音频预览控件和上传按钮（根 `__init__.py` 已声明 `WEB_DIRECTORY`，请勿删除 `web/` 目录）。

## 使用场景

与 MiniMax H3 Audio (T8) 节点配合：

- OAILoadVideo 的 `frames` / `audio` 输出分别接 T8 的 `ref_videos` / `ref_video_audios`（编号成对）；
- OAILoadAudio 输出接 T8 的 `drive_audio` 或 `ref_audios`（独立音频）。

## 版本

- v1.1.0：新增 OAI 视频加载组件、OAI 音频加载组件（含上传按钮与 ComfyUI 0.30 兼容）
