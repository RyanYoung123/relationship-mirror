# Spec Delta

## REMOVED Requirements

### Requirement: 静态锚点库

**Reason**: 静态锚点无法覆盖长尾场景，且需要保存与展示回答正文；新方案改为通过官方 Zhihu CLI 实时检索，只返回索引元数据。

**Migration**: 移除运行时 `AnchorRepository` 与内置 3–5 条静态锚点；由 `zhihu-cli-anchor-indexing` 的关键词提取、CLI 检索与索引清洗接管。

### Requirement: 未授权锚点不可见

**Reason**: 新方案不展示回答正文或摘要，只展示公开索引元数据并跳转知乎原帖，因此不再以本地 `license_status` 作为可见性门槛。

**Migration**: 删除静态授权过滤路径；后端清洗层必须只输出 `author_name`、`question_title`、`answer_url`，不得返回任何正文字段。

### Requirement: 场景标签触发入口

**Reason**: 入口不再由本地锚点标签命中触发，而由分析后提取的关键词与 CLI 检索结果触发。

**Migration**: 结果页改为在存在 `anchor_indexes` 时显示统一入口；展示标签由前端基于 `anchor_keywords` 生成。

### Requirement: 锚点面板只展示真实内容

**Reason**: 新面板只展示索引元数据，不再展示答主原文片段、发布时间、赞同数或授权标识。

**Migration**: 用索引面板替换原文面板；面板字段限定为 `@author_name`、`《question_title》` 与前端生成的场景标签。

### Requirement: 锚点面板仅有两个出口

**Reason**: 合规模式只允许跳转知乎原帖，不再提供咨询按钮或第二个出口。

**Migration**: 每张索引卡片只保留「去知乎看看完整经历」，点击 `window.open(answer_url, '_blank')`；删除咨询状态、`consult_url` 与相关 UI。

### Requirement: 离线同步锚点数据的加载与回退

**Reason**: 运行时改为 CLI 实时检索，不再读取 `data/anchor_library.json`；离线同步脚本与 `MIRROR_ANCHOR_DATA_PATH` 退出产品路径。

**Migration**: 移除本地锚点文件加载、扁平格式适配与回退逻辑；`scripts/fetch_zhihu_anchors.py` 标记 deprecated 并停止被应用引用。
