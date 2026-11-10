// OAI 加载节点的缩放方式联动
// resize_mode 二选一：选中"按倍数缩放"时灰掉 max_size，选中"按最长边限制"时灰掉 scale_by，
// 避免两个参数同时可编辑造成误解。
import { app } from "../../scripts/app.js";

const MODE_BY_FACTOR = "按倍数缩放";
const CONTROLS = {
  OAILoadImage: { byFactor: "scale_by", byMaxSize: "max_size" },
  OAILoadVideo: { byFactor: "scale_by", byMaxSize: "max_size" },
};

function syncWidgets(node, config) {
  const modeWidget = node.widgets?.find((w) => w.name === "resize_mode");
  if (!modeWidget) return;
  const apply = () => {
    const byFactor = modeWidget.value === MODE_BY_FACTOR;
    const factor = node.widgets?.find((w) => w.name === config.byFactor);
    const maxSize = node.widgets?.find((w) => w.name === config.byMaxSize);
    if (factor) factor.disabled = !byFactor;
    if (maxSize) maxSize.disabled = byFactor;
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
    const config = CONTROLS[nodeData.name];
    if (!config) return;
    const onNodeCreated = nodeType.prototype.onNodeCreated;
    nodeType.prototype.onNodeCreated = function () {
      const result = onNodeCreated?.apply(this, arguments);
      syncWidgets(this, config);
      return result;
    };
  },
});
