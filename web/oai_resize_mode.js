// OAI 加载节点的缩放方式联动
// resize_mode 决定第一步缩放的方式，只有对应的参数可用，其余置灰；
// multiple 是独立的第二步对齐，任何时候都可用（0 = 不对齐）。
import { app } from "../../scripts/app.js";

const MODE_INPUTS = {
  "按最长边限制": ["max_size"],
  "按倍数缩放": ["scale_by"],
  "按总像素缩放": ["megapixels"],
  "保持原尺寸": [],
};
const FACTOR_INPUTS = ["max_size", "scale_by", "megapixels"];
const NODES = ["OAILoadImage", "OAILoadVideo"];

function syncWidgets(node) {
  const modeWidget = node.widgets?.find((w) => w.name === "resize_mode");
  if (!modeWidget) return;
  const apply = () => {
    const enabled = MODE_INPUTS[modeWidget.value] ?? [];
    for (const name of FACTOR_INPUTS) {
      const widget = node.widgets?.find((w) => w.name === name);
      if (widget) widget.disabled = !enabled.includes(name);
    }
    node.setDirtyCanvas?.(true, true);
  };
  if (modeWidget.__oaiWrapped) return;
  modeWidget.__oaiWrapped = true;
  const original = modeWidget.callback;
  modeWidget.callback = function (...args) {
    const result = original?.apply(this, args);
    apply();
    return result;
  };
  apply();
}

app.registerExtension({
  name: "OAI.ResizeModeSwitch",
  async beforeRegisterNodeDef(nodeType, nodeData) {
    if (!NODES.includes(nodeData.name)) return;
    const onNodeCreated = nodeType.prototype.onNodeCreated;
    nodeType.prototype.onNodeCreated = function () {
      const result = onNodeCreated?.apply(this, arguments);
      syncWidgets(this);
      return result;
    };
  },
});
