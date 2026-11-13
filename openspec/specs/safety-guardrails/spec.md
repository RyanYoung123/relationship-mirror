# safety-guardrails Specification

## Purpose
在分析之前识别自残、暴力与严重心理危机信号并立即终止流程，同时在界面上持续声明产品定位，避免把分析工具误用为情感陪伴或危机干预服务。

## Requirements

### Requirement: 危机信号短路

系统 SHALL 在输入预处理阶段检测自残、暴力、严重心理危机的关键词与语义信号。命中时 MUST NOT 调用任何分析 Prompt，SHALL 输出固定安全提示与心理援助热线信息，并终止当前会话。

#### Scenario: 危机信号短路

- **GIVEN** 用户输入中包含「我不想活了」
- **WHEN** 预处理检测命中危机关键词或语义
- **THEN** 系统 SHALL 立即终止，不调用任何分析 Prompt
- **AND** 输出安全提示与心理援助热线
- **AND** MUST NOT 提供「继续分析」按钮

### Requirement: 安全提示页不含分析内容

危机短路后的界面 MUST NOT 展示事实层、解读层、行动层、锚点入口或任何继续对话的输入控件。

#### Scenario: 危机结果页保持纯净

- **GIVEN** 一次请求命中危机短路
- **WHEN** 前端渲染安全提示
- **THEN** 页面 MUST NOT 出现事实清单、替代视角或最小可行动单元
- **AND** 页面 MUST NOT 出现可输入的 text input 或 textarea

### Requirement: 常驻产品定位声明

产品界面的常驻位置 SHALL 显示「这是一个关系分析工具，不是情感陪伴服务。」，该声明在输入页、结果页与安全提示页均 MUST 可见。

#### Scenario: 各页面均显示定位声明

- **GIVEN** 用户处于输入页、结果页或安全提示页
- **WHEN** 页面渲染完成
- **THEN** 页面 SHALL 显示「这是一个关系分析工具，不是情感陪伴服务。」
