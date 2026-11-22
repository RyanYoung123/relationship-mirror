# Spec Delta

## REMOVED Requirements

### Requirement: 环境变量鉴权与安全失败

**Reason**: 鉴权与凭证管理改由官方 Zhihu CLI 负责；应用不再直接读取 `ZHIHU_ACCESS_SECRET` 发起 HTTP 请求。

**Migration**: 删除脚本内的 Bearer / `X-Request-Timestamp` 请求逻辑；CLI 未配置凭证时由后端捕获非 0 退出并静默降级为空索引。

### Requirement: 字段映射与清洗

**Reason**: 不再把回答正文写入本地扁平锚点文件；正文、摘要与 HTML 清洗全部退出运行时。

**Migration**: 由 `zhihu-cli-anchor-indexing` 的索引清洗替代，只保留 `author_name`、`question_title`、`answer_url`，丢弃 `Content`、`Summary` 及任何长文本。

### Requirement: API 异常与 Demo 兜底

**Reason**: 不存在「保留旧数据文件」的离线兜底路径；异常处理改为每次分析返回空索引并继续主流程。

**Migration**: CLI 非 0 退出、超时、429/403、凭证缺失或输出不可解析时记录警告并返回空 `anchor_indexes`；分析响应仍为 200。

### Requirement: 离线同步边界

**Reason**: 边界从「运行时只读本地 JSON」改为「运行时只通过官方 CLI 子进程检索」，不再存在离线同步数据文件。

**Migration**: 删除本地锚点文件加载与 `MIRROR_ANCHOR_DATA_PATH` 运行时依赖；FastAPI 只通过 `subprocess` 调用 CLI，MUST NOT 直接请求知乎端点。

### Requirement: 基于关键词搜索的动态 Question 发现

**Reason**: Question ID 发现与 `question_answers` 聚合由官方 CLI 内部完成，应用不再实现搜索接口调用与 URL 正则解析。

**Migration**: 删除 `zhihu_search()` 及 Question ID 解析；应用只把关键词交给 CLI，并解析 CLI 返回的索引条目。

### Requirement: 搜索模式与问题模式的协同

**Reason**: 应用不再支持 `--question-id` / `--question-url` / `--keyword` 三种脚本模式与回退 ID；检索入口统一为「关键词 → CLI」。

**Migration**: 移除脚本参数协同、ID 回退与旧数据文件保留逻辑；`ZHIHU_QUESTION_ID` 与 `ZHIHU_QUESTION_URL` 从配置中移除或标记 deprecated。
