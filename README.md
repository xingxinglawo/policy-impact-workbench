# 制度变更影响工作台

一次比较多个主题在两个日期的有效原文，区分新增、失效、变更、无变化和无证据。页面可读到前后条款、版本编号与责任团队。

## 第一次打开

用之前和之后的原文，解释同一项制度变了什么。 选择日志留存、发布交接、旧归档和无证据样例，能够看到变更、新增、失效和无证据。点击下载可带走 Markdown 报告。

[查看完整运行步骤](#运行)

![制度工作台的实际运行页面](./docs/impact-demo.png)

## 新增功能

- 每份报告复用一个 MCP stdio 会话。调用中途失败时，整批切到本地证据，避免一份报告混用不同来源。
- 用排序后的证据和日期生成内容摘要。打乱主题顺序、重复主题或触发回退，只要证据相同，报告编号就稳定。
- 导出 Markdown 变更报告。页面会核对下载的报告编号和刚刚查看的结果。
- 固定样例逐项校验结论与前后引用。包含新增、失效、变更和无证据四种场景。

## 运行

需要 Python 3.12。在虚拟环境里安装依赖。

```sh
python -m pip install -r requirements.txt
python verify.py
python verify_agent.py
python verify_impact.py
python -m uvicorn app:app --host 127.0.0.1 --port 8021
```

浏览器打开 http://127.0.0.1:8021/impact，勾选四个主题，用默认日期比较，并下载 Markdown。再按「运行评测」，对照 4/4。原有单条查询在首页。本项目默认使用本地样例与真实 MCP stdio，LLM 摘要可按 [原运行说明](运行说明.md) 另外配置。

可将环境变量 `POLICY_MCP_DISABLED` 设为 `1` 并重启，演示 MCP 不可用时的本地回退。用相同主题与日期比较，报告编号仍可核对。

| 接口 | 用途 |
| --- | --- |
| `POST /api/impact` | 接收 `topics`、`before`、`after` |
| `POST /api/impact/report` | 下载相同查询的 Markdown |
| `GET /api/impact/evaluate` | 返回固定用例通过数与差异 |

代码从原作品集的简历21项目1延伸。参考 Ragas 将证据与生成效果分别评估的思路，本项目评测的是日期、结论与引用 ID 的精确匹配。 [Ragas 论文](https://arxiv.org/abs/2309.15217)
