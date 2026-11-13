# interpretation-grounding Specification

## Purpose
在事实层之上生成多条带置信度与证据出处的替代视角，显式区分有据与无据的解读，让用户看到的是可追溯的推演而不是貌似确定的结论。

## Requirements

### Requirement: 解读必须绑定事实证据

每条解读 SHALL 携带 `evidence_ids` 数组，元素必须引用事实层已存在的证据 ID。UI SHALL 在用户点击某条解读时高亮事实层中对应的证据。

#### Scenario: 解读引用事实证据

- **GIVEN** 事实层包含 E-001（「对方 6 小时未回复」）和 E-002（「此前对话正常」）
- **WHEN** 解读层生成「对方可能只是忙于其他事情」这一替代视角
- **THEN** 该视角 SHALL 附带 `evidence_ids: ["E-001", "E-002"]`
- **AND** 用户点击该视角时，事实层中对应的证据 SHALL 高亮

### Requirement: 无据解读的识别与默认折叠

当某条解读在事实层中找不到支撑证据时，系统 SHALL 将其标记为 `unsupported: true`，UI 默认折叠该条目，仅显示提示「有一点在你的描述中没有直接的事实依据」。

#### Scenario: 无据解读被识别

- **GIVEN** 用户叙述中包含「他每次都是这样，从来不在乎我」
- **WHEN** 解读层运行且事实层没有支撑「每次」「从来」的证据
- **THEN** 系统 SHALL 输出一条标记为 `unsupported: true` 的解读条目
- **AND** UI 默认折叠该条目，仅显示「有一点在你的描述中没有直接的事实依据」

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
