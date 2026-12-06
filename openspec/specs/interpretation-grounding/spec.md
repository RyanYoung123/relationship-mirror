# interpretation-grounding Specification

## Purpose
在事实层之上生成多条带置信度与证据出处的替代视角，显式区分有据与无据的解读，让用户看到的是可追溯的推演而不是貌似确定的结论。

## Requirements

### Requirement: 解读必须绑定事实证据

每条解读 SHALL 携带 `evidence_ids` 数组，元素必须引用事实层已存在的证据 ID。事实行 SHALL 使用浅灰背景的证据 Chip，等宽字体显示 `E-###` 与事实正文。用户点击解读时，对应证据 SHALL 既有文字/下划线高亮，也在解读卡片与证据卡片之间平滑绘制极细 SVG 曲线；该连线 MUST NOT 大幅位移布局，且不得替代可读的 ID 与高亮。

#### Scenario: 解读引用事实证据

- **GIVEN** 事实层包含 E-001（「对方 6 小时未回复」）和 E-002（「此前对话正常」）
- **WHEN** 解读层生成「对方可能只是忙于其他事情」这一替代视角
- **THEN** 该视角 SHALL 附带 `evidence_ids: ["E-001", "E-002"]`
- **AND** 用户点击该视角时，事实层中对应的证据 SHALL 高亮

#### Scenario: 证据行呈现为 Chip

- **GIVEN** 事实层包含 `E-001`
- **WHEN** 渲染该事实行
- **THEN** 证据 SHALL 使用等宽字体与极浅灰背景，形成类似 `[ E-001 : ... ]` 的标签样式
- **AND** 事实 ID、事实文本与 `data-testid="fact-row-E-001"` 保持可访问和可定位

#### Scenario: 动态连线对应正确证据

- **GIVEN** 用户点击含 `evidence_ids=["E-001", "E-002"]` 的推演
- **WHEN** 连线绘制完成
- **THEN** `E-001` 与 `E-002` 对应事实卡片 SHALL 高亮
- **AND** 曲线 SHALL 从当前推演卡片连接到各自证据卡片，数量不超过实际引用数
- **AND** 连线 SHALL 仅为装饰，MUST NOT 遮挡正文或变成弹窗
- **AND** 即使减少动效或被忽略，用户仍可通过证据 ID 与下划线识别映射

#### Scenario: 未被引用的证据保持安静

- **GIVEN** `P-001` 只引用 `E-001` 与 `E-002`
- **WHEN** 用户点击 `P-001`
- **THEN** `E-003` 的 `data-highlighted` SHALL 保持 `"false"`
- **AND** `E-003` MUST NOT 出现下划线、水波纹或连线高亮

### Requirement: 无据解读的识别与默认折叠

当某条解读在事实层中找不到支撑证据时，系统 SHALL 将其标记为 `unsupported: true`，UI 默认折叠该条目，仅显示提示「有一点在你的描述中没有直接的事实依据」。无据条目 SHALL 使用虚线边框或约 0.6 透明度，并附极小的灰色 `(?)` 提示图标，悬浮时显示解释；MUST NOT 使用红色警告色。

#### Scenario: 无据解读被识别

- **GIVEN** 用户叙述中包含「他每次都是这样，从来不在乎我」
- **WHEN** 解读层运行且事实层没有支撑「每次」「从来」的证据
- **THEN** 系统 SHALL 输出一条标记为 `unsupported: true` 的解读条目
- **AND** UI 默认折叠该条目，仅显示「有一点在你的描述中没有直接的事实依据」

#### Scenario: 无据解读温和降级

- **GIVEN** 条目 `unsupported: true`
- **WHEN** 渲染该条目
- **THEN** 边框 SHALL 为虚线或整体透明度 SHALL 不高于 0.7
- **AND** 条目旁 SHALL 显示极小的灰色 `(?)` 提示图标，悬浮时可查看解释
- **AND** 计算文本颜色 MUST NOT 采用红色警告色，且解释文字保持可读

### Requirement: 替代视角数量与置信度

解读层 SHALL 生成 2 至 3 个替代视角，每个视角 SHALL 标注置信度（high / medium / low）。低置信度视角 MUST 默认折叠，用户需主动点击「展开低置信度推演」后才可见。

#### Scenario: 低置信度视角默认隐藏

- **GIVEN** 解读层生成了一个置信度为 low 的视角「对方可能在用冷暴力测试你」
- **WHEN** 结果页渲染
- **THEN** 该视角 SHALL 处于折叠状态
- **AND** 用户需要主动点击「展开低置信度推演」才能看到其内容

#### Scenario: 视角数量在约束范围内

- **GIVEN** 一次通过校验的分析请求
- **WHEN** 解读层返回结果
- **THEN** 替代视角数量 SHALL 在 2 到 3 之间
- **AND** 每个视角 SHALL 带有 high、medium 或 low 之一的置信度

### Requirement: 推演边界声明

每个替代视角 SHALL 附带声明「这是基于有限信息的推演，不是事实。」，该声明 MUST 与视角内容同时可见，不可默认折叠。

#### Scenario: 每个视角都显示边界声明

- **GIVEN** 解读层返回三个替代视角
- **WHEN** 结果页渲染
- **THEN** 三个视角旁 SHALL 各显示一次「这是基于有限信息的推演，不是事实。」

### Requirement: 场景标签

每个替代视角 SHALL 携带零个或多个 `scene_tags`，用于与答主经历锚点做匹配；标签 MUST 来自预置的场景标签集合，MUST NOT 由前端自由编造。

#### Scenario: 视角带场景标签

- **GIVEN** 解读层生成视角「对方可能在用冷暴力测试你」
- **WHEN** 结果序列化返回
- **THEN** 该视角 SHALL 带有场景标签，例如 `["冷暴力"]`
- **AND** 标签 SHALL 属于预置标签集合
