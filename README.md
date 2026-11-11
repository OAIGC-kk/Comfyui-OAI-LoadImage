# Comfyui-OAI-LoadImage

OAI 系列媒体加载节点集合（ComfyUI 自定义节点），全部为空值安全设计：
不选任何文件提交不会报错，输出 None 让下游节点跳过对应槽位。

## 节点列表

| 节点 | 类名 | 输出 | 说明 |
|---|---|---|---|
| OAI 图像加载组件 | OAILoadImage | IMAGE | "不使用图片"占位符 + 图片上传按钮；支持等比缩放 |
| OAI 视频加载组件 | OAILoadVideo | IMAGE, AUDIO | "不使用视频"占位符 + 视频上传按钮；视频无音轨时 audio 输出 None；支持等比缩放 |
| OAI 音频加载组件 | OAILoadAudio | AUDIO | "不使用音频"占位符 + 音频上传按钮 |

分类：`OAI/loaders`

## 等比缩放

尺寸处理分两步，**两步可叠加**（等价于原生 `Resize Image/Mask` 串联两个节点）：

**第一步**：`resize_mode` 四选一，只生效选中的那一种（未选中的参数在界面上置灰）

| resize_mode | 生效参数 | 行为 |
|---|---|---|
| 按最长边限制（默认） | `max_size`（默认 1024） | 最长边超过上限才等比压缩；未超过原样传递，不做任何处理 |
| 按倍数缩放 | `scale_by`（默认 1.0） | 按倍数等比放大或缩小 |
| 按总像素缩放 | `megapixels`（默认 1.0） | 缩放到目标总像素（1 MP = 1024×1024），保持比例；可放大也可缩小 |
| 保持原尺寸 | — | 不做第一步缩放 |

**第二步**：`multiple`（默认 0 = 不对齐，始终可编辑）——非 0 时把第一步的结果等比放大到覆盖目标区域，再居中裁剪，使宽高都是该倍数的整数倍。例如「总像素 1 MP + 对齐 32」= 先缩到 1 MP 再对齐 32，与原生两节点串联输出逐像素一致。

对齐倍数需要居中裁剪，会切掉少量边缘，这一点与原生 `scale to multiple` 相同。

- **OAI 图像加载组件**：另提供 `upscale_method`（nearest-exact / bilinear / area / bicubic / lanczos，默认 lanczos）。
- **OAI 视频加载组件**：缩放发生在解码阶段（把目标宽度交给 VHS，高度按原比例推算），不会先把原始尺寸的整段帧解进内存；宽高由像素取整产生的最差比例偏差实测约 0.1%。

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
- `web/oai_resize_mode.js` 负责缩放方式的联动：切换 `resize_mode` 时把未选中的参数置灰。

## 使用场景

与 MiniMax H3 Audio (T8) 节点配合：

- OAILoadVideo 的 `frames` / `audio` 输出分别接 T8 的 `ref_videos` / `ref_video_audios`（编号成对）；
- OAILoadAudio 输出接 T8 的 `drive_audio` 或 `ref_audios`（独立音频）。

## 版本

- v1.2.0：图像与视频加载组件新增等比缩放（`resize_mode` 四选一 + `multiple` 倍数对齐可叠加；视频在解码期缩放）
- v1.1.0：新增 OAI 视频加载组件、OAI 音频加载组件（含上传按钮与 ComfyUI 0.30 兼容）
