# 锚点索引：CLI 检索、合规展示与空态

「照见 / Mirror」不再内置静态答主经历，也不保存或展示回答正文。分析完成后，后端从场景标签与事实中提取关键词，通过**官方知乎 CLI**检索，只把可跳转的索引元数据交给前端。

## 1. 数据流

```text
分析完成
  → 使用关系上下文（relationship_type + relationship_subject）
  → 从事实中提取具体的主体 + 行为（最多 3 个）
  → 官方 CLI：search zhihu --query <used_keyword> --count 5
  → 清洗：只保留 ContentType == Answer 的 author_name / question_title / answer_url
  → API：anchor_status + anchor_keywords + used_keyword + anchor_indexes
  → 前端：@作者 + 《问题标题》 + 前端生成的场景标签
  → 用户点击「去知乎看看完整经历」跳到原帖
  → 空结果 / 技术异常：分别渲染话题推荐 / 固定善意降级
```

- 只使用第一个具体关键词执行一次 CLI；其他关键词只用于前端标签。
- 原始事实与想法不会进入 CLI 参数。
- 关系未知时不调用 CLI，`anchor_status=needs_relationship`、`used_keyword=null`，前端只显示「补充关系后再匹配」。

### 1.1 关系上下文

输入只写「他/她」时，系统无法知道是「男朋友」还是「同事」。分析前会做关系预检：

- facts/thoughts 中高置信度声明自动使用：`我男朋友...`、`他是我男朋友...`、`我借给好朋友...`、`同组的老员工...`、事实句首的 `男朋友...`。
- 关系词表覆盖同义词：`朋友 / 好友 / 好朋友 / 闺蜜 / 同学`、`同事 / 领导 / 老员工` 等；同类型多个候选时取最早出现的明确目标。
- 高置信度目标优先于后文旁观的裸提及，例如「同组的老员工……领导听了频频点头」应识别为 `work / 老员工`，不是 `领导`。
- 比较句、第三方关系不自动判定：`普通朋友都不如`、`他发小`、`他朋友`、`他的好朋友` 都会被忽略。
- 只有代词或关系不明确：可先调用一次结构化 LLM 关系解析器；高置信度输入不调用。解析结果必须包含可验证的原文证据与置信度，失败、超时或低于阈值时返回 `needs_relationship`，前端内联选择关系。
- 「不确定」：分析照常进行，但跳过 CLI 锚点搜索。
- 「其他」：输入具体关系，先做确定性大类映射；无法映射且未选大类时为 `unknown`。
- 即使关系已匹配，结果页仍提供「关系不对？修改」；修改后只 rematch 锚点，仍限 2 次。

关系已知时，即使事实只写「他一直没有回复」，也会使用所选主体生成查询，例如 `男朋友 不回消息`。

具体词示例：

| 输入事实 | `used_keyword` |
| --- | --- |
| 男朋友不回消息 | `男朋友 不回消息` |
| 对象因为太忙而没回消息 | `对象 不回消息` |
| 伴侣最近很敷衍 | `伴侣 敷衍` |
| 同事抢了我的项目功劳 | `同事 抢功` |
| 父母总是否定我、贬低我 | `父母 贬低` |
| 借给好朋友 5000 块，问还钱，对方说手头紧 | `朋友 借钱不还` |
| 同组老员工抢在我前面发言，说框架是他搭的 | `同事 抢功` |

查询主体会做归一化：`好朋友 → 朋友`、`老员工 → 同事`，其他显式主体保留原词。负例：`借给朋友 5000 块，他按时还了` 不能生成「借钱不还」；`同事分享了方案框架` 不能生成「抢功」。

`边界`、`沟通`、`内耗`、`职场冲突`、`家庭沟通` 等抽象词 MUST NOT 进入检索。

## 2. 索引字段

| 字段 | 说明 |
| --- | --- |
| `author_name` | 答主昵称 |
| `question_title` | 问题标题 |
| `answer_url` | 知乎回答链接，必须是 `http(s)` 且主机为 `zhihu.com` |

`ContentText` 只允许在内存中短暂用于语义重排，不进入 API 响应、日志或存储；`Content`、`Summary`、HTML 正文、发布时间、赞同数、授权状态与咨询信息同样不会暴露。清洗只保留 `ContentType == "Answer"`，最多 5 条，并跳过 Article、缺字段、非知乎链接与重复链接。真实 CLI 的作者字段是 `Data.Items[].AuthorName`。

## 2.1 语义重排：表面匹配 vs 内核匹配

CLI 返回候选后、生成 `anchor_indexes` 前，系统会做一次关系类型 + 冲突性质的双轴判断：

| 维度 | 取值 |
| --- | --- |
| 关系类型 | `romantic`、`family`、`work`、`friend`、`stranger`、`unknown` |
| 冲突性质 | `busy_neglect`、`misunderstanding`、`disinterest`、`control`、`betrayal`、`jealousy`、`boundary`、`avoidance`、`debt`、`work_credit`、`other` |

- **表面匹配**：事件词相同，但关系类型或冲突性质不同，例如“伴侣忙碌不回消息”与“相亲对象厌烦不回消息”。必须丢弃。
- **内核匹配**：关系类型与冲突性质都一致，事件措辞可以不同。才允许保留。
- 确定性关键词命中债务或职场功劳时，系统会把 `debt` / `work_credit` 作为显式冲突域传给重排，优先于模型自己的判断。
- 任一维度为 `unknown` 或判断不确定时，丢弃候选并返回 `anchor_status=no_match`。
- 重排超时或报错属于技术异常，返回空索引并设置 `anchor_status=error`。
- 关系为 `unknown` 时不会调用 CLI，也不会提供直搜入口；前端显示「补充关系后再匹配」。
- 关系已知但无匹配时，显示话题推荐；`used_keyword` 非空时才额外提供次级直搜。

## 2.2 结构化冲突域兜底

确定性关键词提取仍是第一选择。只有它返回空列表时，系统才会调用一次受限的 `ConflictDomainResolver`：

- 只读取已清洗的 `facts` 与 `perspectives`，不发送原始 `thoughts`。
- 只能输出预置 `conflict_domain`、`evidence`、`confidence`，不能生成搜索词、URL 或标签。
- `evidence` 必须是 `facts` / `perspectives` 文本中真实出现的连续子串。
- 置信度低于 `MIRROR_ANCHOR_CONFLICT_LLM_MIN_CONFIDENCE`、非法 JSON、超时、未知枚举或 `other` 时，一律回退 `no_match`，不调用 CLI。
- 接受后用固定模板生成查询词，主体沿用关系主体归一化：`好朋友`→`朋友`、`老员工`→`同事`；没有主体时只使用行为词。

| `conflict_domain` | 查询行为 |
| --- | --- |
| `debt` | `借钱不还` |
| `work_credit` | `抢功` |
| `no_reply` | `不回消息` |
| `belittle` | `贬低` |
| `control` | `控制` |
| `boundary` | `排挤` |
| `jealousy` | `猜疑` |
| `betrayal` | `出轨` |
| `avoidance` | `冷战` |
| `misunderstanding` | `误会` |
| `other` | 不生成，回退 `no_match` |

`used_keyword` 仍然等于实际传给 CLI 的 `--query`；模板词不会作为“建议词”单独展示。

## 3. 配置

| 环境变量 | 默认值 | 说明 |
| --- | --- | --- |
| `ZHIHU_CLI_COMMAND` | 空，回退 `zhihu-cli` | CLI 可执行文件路径 |
| `ZHIHU_CLI_TIMEOUT_SECONDS` | `3` | 单次执行超时 |
| `ZHIHU_CLI_DAILY_QUOTA` | `5000` | 每日调用上限，UTC 跨日重置 |
| `ZHIHU_CLI_LIMIT` | `5` | `--count` 参数，范围 1–10；输出最多 5 条 |
| `MIRROR_ANCHOR_RERANK_ENABLED` | `true` | 是否执行语义重排 |
| `MIRROR_ANCHOR_RERANK_TIMEOUT_SECONDS` | `5` | 单次重排超时 |
| `MIRROR_ANCHOR_CONFLICT_LLM_ENABLED` | `true` | 是否启用结构化冲突域兜底 |
| `MIRROR_ANCHOR_CONFLICT_LLM_TIMEOUT_SECONDS` | `2` | 单次冲突域解析超时 |
| `MIRROR_ANCHOR_CONFLICT_LLM_MIN_CONFIDENCE` | `0.7` | 接受解析结果的最低置信度 |

鉴权由 CLI 自己管理。应用不读取知乎 Access Secret，也不在 FastAPI 内直接发知乎 HTTP 请求。

## 4. 失败与降级

所有情况都会返回空 `anchor_indexes`，分析主流程仍返回 200，但状态不同：

| 场景 | `anchor_status` | `used_keyword` |
| --- | --- | --- |
| CLI 未安装或不可执行 | `error` | 实际尝试的查询词（若已生成） |
| 非 0 退出码 | `error` | 实际尝试的查询词 |
| 超过 3 秒 | `error` | 实际尝试的查询词 |
| 输出不是可解析 JSON | `error` | 实际尝试的查询词 |
| 语义重排超时、LLM 报错或输出无法解析 | `error` | 实际查询词 |
| 每日配额耗尽 | `no_match` | `null` |
| 没有可提取关键词且冲突域兜底未接受 | `no_match` | `null` |
| 结果缺少必要字段、不是 Answer 或链接不是知乎域名 | `no_match` | 实际查询词 |
| 语义重排成功但全部丢弃 | `no_match` | 实际查询词 |

技术异常（`error`）与「成功但为空」（`no_match`）在前端必须区分：前者显示固定加粗善意降级，不展示错误码、红色警告或直搜；后者显示话题推荐与次级直搜。

警告日志只包含异常类型，不包含关键词、stdout、stderr、候选标题、`ContentText` 或正文。

## 5. 前端展示

- 有索引：显示「有人走过类似的路」入口；面板只展示 `@答主`、`《问题标题》`与场景标签。面板以右侧抽屉形式在 350ms 内滑入，背景使用 `backdrop-filter: blur(10px)`，仅带轻微阴影，形成档案索引质感。
- 每张卡片唯一出口是「去知乎看看完整经历」，按钮右侧带装饰外链箭头 `↗`，使用 `window.open(answer_url, "_blank")`。
- `anchor_status=needs_relationship`：只显示「补充关系后再匹配」，不提供话题或直搜。
- `matched` / `no_match` / `error` 时仍显示「关系不对？修改」；修改后只 rematch 锚点。
- 用户补充关系后调用 `POST /api/anchors/rematch`；只重跑关键词提取、CLI 与 rerank，不重跑三次分析 LLM；最多 2 次/分析。
- `anchor_status=no_match`：显示望远镜线稿（`aria-hidden`）与主句「暂时没有找到完全同频的经历。但真实的答案，往往在知乎的讨论里。」，不使用人物、机器人或 AI 人格，并按 `anchor_topic` 展示话题推荐：

  | `anchor_topic` | 话题标签 | 搜索 query |
  | --- | --- | --- |
  | `romantic` | 亲密关系与沟通 | `亲密关系 沟通` |
  | `family` | 家庭关系与沟通 | `家庭关系 沟通` |
  | `work` | 职场沟通与边界 | `职场沟通 边界` |
  | `friend` | 朋友关系与沟通 | `朋友关系 沟通` |
  | `stranger` | 人际边界与沟通 | `人际边界 沟通` |
  | `general` | 人际关系与沟通 | `人际关系 沟通` |
  | `friend_debt` | 朋友关系与金钱 | `朋友关系 金钱` |
  | `work_credit` | 职场功劳与沟通 | `职场功劳 沟通` |

- `debt` 优先映射为 `friend_debt`，`work_credit` 优先映射为 `work_credit`；其他冲突域沿用关系类型话题。
- 旧缓存缺少 `anchor_topic` 时回退 `general`，MUST NOT 默认「亲密关系与沟通」。
- `anchor_status=no_match` 且 `used_keyword` 非空：额外显示次级直搜「去知乎搜索「{used_keyword}」」。
- `anchor_status=no_match` 且 `used_keyword = null`：只显示主句与话题推荐，不提供直搜。
- `anchor_status=error`：加粗显示固定三句善意降级文案；不显示错误码、红色警告、话题或直搜，事实层与行动卡照常渲染。
- 场景标签由前端 `web/lib/anchorTags.ts` 根据 `anchor_keywords` 生成，不读取问题标题或摘要。

## 6. 验证

```bash
uv run pytest tests/test_relationship.py tests/test_keyword_extractor.py \
  tests/test_conflict_domain.py \
  tests/test_zhihu_cli.py tests/test_cli_quota.py tests/test_anchor_index.py \
  tests/test_anchor_rerank.py tests/test_prompts.py \
  tests/test_rematch_limiter.py tests/test_api.py -q
npm --prefix web run test:e2e -- e2e/intake.spec.ts e2e/anchor-index.spec.ts
```

- 后端覆盖：关系检测、其他关系映射、关系主体注入、未知关系跳过 CLI、双轴重排、结构化冲突域兜底与模板、`error` / `no_match` 区分、rematch 2 次限制、日志不含 stdout/stderr。
- 前端覆盖：关系选择、其他关系输入、`needs_relationship` 无直搜、空态话题推荐、`error` 善意降级、补充关系后只调用 rematch、Escape 关闭。
- 真实召回用 `tests/test_zhihu_cli_live.py` 显式验证；默认跳过，`ZHIHU_CLI_LIVE=1` 时四个场景各消耗一次 CLI 调用，包含 `朋友 借钱不还` 与 `同事 抢功`。语义重排与 rematch 测试使用 fake LLM/CLI。

## 7. 上线检查

- [ ] `ZHIHU_CLI_COMMAND` 指向可执行文件，或 `zhihu-cli` 已在 `PATH` 中。
- [ ] CLI 已完成鉴权，能返回 JSON。
- [ ] `ZHIHU_CLI_DAILY_QUOTA` 不超过平台额度。
- [ ] 结果页只出现索引与跳转，不出现回答正文或摘要。
- [ ] 关系缺失时先让用户补充关系，不直接使用「不回消息」等宽泛词搜索。
- [ ] `needs_relationship` 时无直搜入口；补充关系后 rematch 最多 2 次。
- [ ] 日志中不出现关键词、stdout、stderr、`ContentText`、`Summary` 或 `Content`。
