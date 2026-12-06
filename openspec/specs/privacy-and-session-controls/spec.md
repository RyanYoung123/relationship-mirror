# privacy-and-session-controls Specification

## Purpose

在不引入账号或聊天体系的前提下，让用户随时清空本地分析结果、重新开始，并能查看简洁、可信的数据与隐私说明。

## Requirements

### Requirement: 全局重置入口

系统 SHALL 在输入页与结果页角落提供极简的「清空并重新开始」入口。点击后系统 SHALL 清空输入字段、将视图重置为最初的 `intake`，清除本地分析结果缓存 `mirror:last-result`，并 MUST 保留 `mirror:splash-seen`。

#### Scenario: 结果页一键重置

- **GIVEN** 用户停留在结果页
- **WHEN** 用户点击「清空并重新开始」
- **THEN** 页面 SHALL 回到输入页 `intake`
- **AND** 所有输入字段 SHALL 为空
- **AND** `mirror:last-result` SHALL 被清除
- **AND** `mirror:splash-seen` SHALL 保持不变
- **AND** MUST NOT 触发新的分析请求

#### Scenario: 输入页一键重置

- **GIVEN** 用户停留在输入页且已填写内容
- **WHEN** 用户点击「清空并重新开始」
- **THEN** 输入字段 SHALL 全部清空
- **AND** 视图 SHALL 保持在 `intake`
- **AND** 本地分析结果缓存 SHALL 被清除
- **AND** `mirror:splash-seen` SHALL 保持不变

### Requirement: 结果缓存不跨刷新恢复

系统 SHALL NOT 在页面刷新后恢复上一次分析结果。页面挂载时 SHALL 清除上一次页面会话遗留的 `mirror:last-result`，且 MUST NOT 重新请求分析接口；`mirror:splash-seen` 不受影响。

#### Scenario: 刷新后不恢复结果

- **GIVEN** 用户已获得一次分析结果
- **WHEN** 用户刷新页面
- **THEN** 页面 SHALL 回到输入页 `intake`
- **AND** `mirror:last-result` SHALL 被清除
- **AND** `mirror:splash-seen` SHALL 保持不变
- **AND** MUST NOT 重新请求 `/api/analyses`

### Requirement: 数据与隐私说明弹窗

输入页底部 SHALL 提供「数据与隐私说明」入口。点击后 SHALL 打开带背景模糊的极简弹窗，展示三条固定声明，底部仅保留一个「我知道了」按钮。关闭弹窗后输入页内容 SHALL 保持不变。

#### Scenario: 查看隐私声明

- **GIVEN** 用户停留在输入页
- **WHEN** 用户点击「数据与隐私说明」
- **THEN** 弹窗 SHALL 打开并带背景模糊
- **AND** SHALL 展示：
  1.「不保存输入：您的倾诉仅用于本次分析，从不存储。」
  2.「刷新即焚：分析结果仅在当前会话有效，关闭即销毁。」
  3.「索引与跳转：答主经历来自知乎索引，点击将跳转至知乎原帖阅读。」
- **AND** 弹窗底部 SHALL 只有一个「我知道了」按钮

#### Scenario: 关闭隐私声明

- **GIVEN** 隐私说明弹窗已打开
- **WHEN** 用户点击「我知道了」
- **THEN** 弹窗 SHALL 关闭
- **AND** 输入页已填写内容 SHALL 保持不变
- **AND** MUST NOT 触发分析请求
