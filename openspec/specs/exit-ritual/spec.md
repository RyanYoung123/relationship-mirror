# exit-ritual Specification

## Purpose
在用户点击「回到现实」后，用一段短小、场景匹配的临别赠言和一次可选的隐藏彩蛋，给分析一个明确的结束，同时不制造停留压力、不推荐内容，也不把产品变成陪伴。

## Requirements

### Requirement: 关系基调判定

系统 SHALL 从前端已有的分析结果（事实、视角文本、场景标签）确定性地推断关系基调，取值为 `social`、`romantic`、`family` 或 `general`。判定 MUST NOT 新增 LLM 调用，也 MUST NOT 修改后端响应契约。

#### Scenario: 职场场景判定为 social

- **GIVEN** 分析结果的事实或视角中出现「同事」「职场」「抢功」「领导」「项目」等词
- **WHEN** 系统推断关系基调
- **THEN** 基调 SHALL 为 `social`

#### Scenario: 亲密关系场景判定为 romantic

- **GIVEN** 分析结果包含「伴侣」「男朋友」「女朋友」「冷暴力」「已读不回」等词或对应场景标签
- **WHEN** 系统推断关系基调
- **THEN** 基调 SHALL 为 `romantic`

#### Scenario: 家庭场景判定为 family

- **GIVEN** 分析结果包含「父母」「妈妈」「爸爸」「家人」「亲戚」等词
- **WHEN** 系统推断关系基调
- **THEN** 基调 SHALL 为 `family`

#### Scenario: 无匹配时使用 general

- **GIVEN** 分析结果没有命中任何基调关键词
- **WHEN** 系统推断关系基调
- **THEN** 基调 SHALL 为 `general`

### Requirement: 场景匹配的临别赠言

点击「回到现实」后，系统 SHALL 展示 ExitScreen，并从对应基调池与 `general` 池的合集里随机抽取一句静态赠言。赠言 SHALL 以缓慢淡入呈现，MUST NOT 推荐电影、书单或长篇名言。

#### Scenario: social 场景的赠言

- **GIVEN** 用户完成一次「职场同事抢功」分析，基调为 `social`
- **WHEN** 用户进入 ExitScreen
- **THEN** 系统 SHALL 从 `social` 或 `general` 池中随机抽取一句
- **AND** 赠言 SHALL 以极慢淡入显示在屏幕中央
- **AND** 页面 SHALL 仅保留「我已准备好，去面对现实」按钮与底部彩蛋入口
- **AND** MUST NOT 出现电影推荐、长篇名言或额外导航

#### Scenario: 赠言来自静态文案

- **GIVEN** 用户多次进入同一基调的 ExitScreen
- **WHEN** 抽取赠言
- **THEN** 结果 SHALL 来自预置静态池
- **AND** MUST NOT 调用 LLM 或生成新的文案
- **AND** 文案长度 SHALL 保持为一至两句短句

### Requirement: 隐藏彩蛋的按需展示

ExitScreen 底部 SHALL 显示微小入口「如果你觉得现在有些沉重，可以点这里」。点击后 SHALL 在赠言下方平滑淡入一条心理学贴士或沟通实操小技巧，入口文字 SHALL 隐藏或改变状态。

#### Scenario: 彩蛋展开

- **GIVEN** 用户停留在 ExitScreen
- **WHEN** 用户点击底部彩蛋入口
- **THEN** 系统 SHALL 在赠言下方淡入一条短贴士
- **AND** 入口文字 SHALL 消失或变为已展开状态
- **AND** 页面 MUST NOT 发生路由跳转
- **AND** MUST NOT 展示长篇大论

### Requirement: 关闭并重置

用户点击「我已准备好，去面对现实」后，系统 SHALL 立即清空所有本地状态，并淡出至纯白底色，随后回到输入页。

#### Scenario: 关闭与状态清空

- **GIVEN** 用户停留在 ExitScreen
- **WHEN** 用户点击「我已准备好，去面对现实」
- **THEN** 系统 SHALL 清空 `sessionStorage` 中的分析结果与开屏状态
- **AND** SHALL 以白色遮罩淡出
- **AND** SHALL 回到输入页
- **AND** MUST NOT 保留上一轮结果、赠言或彩蛋状态
