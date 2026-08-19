// OAI-AudioLoader 前端修复
// 背景: 后端 INPUT_TYPES 里 audio 带 audio_upload 时, 前端 Comfy.UploadAudio 扩展
// 会注入 AUDIOUPLOAD 上传 widget, 但该 widget 初始化时依赖 audioUI 预览控件;
// 而 audioUI 只对原生音频节点(LoadAudio/SaveAudio/PreviewAudio 等)自动创建,
// 自定义节点会因找不到 audioUI 抛 TypeError 导致节点无法添加到画布。
// 修复: 为 OAILoadAudio 按正确顺序(audio -> audioUI -> upload)补注入两个 widget,
// 复用前端已有的 AUDIO_UI / AUDIOUPLOAD 实现。
import { app } from "../../scripts/app.js";

app.registerExtension({
  name: "OAI.UploadAudioFix",
  async beforeRegisterNodeDef(nodeType, nodeData) {
    if (nodeData.name !== "OAILoadAudio") return;
    const audio = nodeData.input.required.audio;
    nodeData.input.required = {
      audio,
      audioUI: ["AUDIO_UI", {}],
      upload: ["AUDIOUPLOAD", {}],
    };
  },
});
