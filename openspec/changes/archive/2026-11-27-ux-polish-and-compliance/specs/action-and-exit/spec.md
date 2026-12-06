# Spec Delta

## MODIFIED Requirements

### Requirement: 分析后的三个出口

分析结果页 MUST NOT 存在用于自由对话的 text input 或 textarea，SHALL 显示三个主要按钮：「再看一遍」「补充信息」「回到现实」。页面角落 MAY 提供一个极简的「清空并重新开始」辅助控制；该控制 MUST NOT 被实现为聊天入口或第四个分析出口。

#### Scenario: 分析完成后无聊天入口

- **GIVEN** 用户完成一次完整分析
- **WHEN** 结果页渲染
- **THEN** 页面 MUST NOT 存在可输入的 text input 或 textarea
- **AND** SHALL 显示「再看一遍」「补充信息」「回到现实」三个主要按钮
- **AND** 角落 MAY 显示「清空并重新开始」辅助控制
- **AND** 该辅助控制 MUST NOT 打开聊天或新增分析出口

#### Scenario: 角落重置不构成第四出口

- **GIVEN** 结果页显示三个主要出口
- **WHEN** 用户看到角落的「清空并重新开始」
- **THEN** 该入口 SHALL 只执行本地状态重置
- **AND** MUST NOT 触发新的分析请求
- **AND** MUST NOT 被计入「再看一遍 / 补充信息 / 回到现实」三个主出口
