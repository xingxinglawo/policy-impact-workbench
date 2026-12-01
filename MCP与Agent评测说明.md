# 制度版本核验 Agent

工作流通过真实的 MCP stdio 调用三个本地只读工具。先找指定日期生效的制度，再查当前版本责任团队。选择版本比较时，继续对照上一条生效版本。页面会展示证据、版本差异和工具轨迹。工具调用顺序由可复验的工作流决定，连接已有本地模型时可追加摘要。

## 启动和演示

进入项目目录，建议先创建 Python 3.12 虚拟环境，再执行：

```powershell
python -m pip install -r requirements.txt
python -m uvicorn app:app --host 127.0.0.1 --port 18141
```

打开 http://127.0.0.1:18141，选择「MCP 核验与版本比较」。在日志留存主题查询 2026-10-01 可得到 RET-02、上一版 RET-01 和三次工具调用。日期切到 2025-12-31 时只有证据检索一步。设置环境变量 POLICY_MCP_DISABLED=1 后重新启动，可测试工具传输不可用时改用原本的本地证据。

原「按日期查原文」模式仍可使用，原 MODEL_URL 与 MODEL_NAME 环境变量可继续接入兼容模型服务。

## 测试

- `python verify.py` 回归原有日期检索和模型不可用处理。
- `python verify_agent.py` 通过 API 运行 Agent评测样例.json，核对生效边界、无证据、工具调用顺序、版本对照和退化结果。测试使用 SDK 会话与真实子进程。评测判断来自预期结果和工具结构，与模型输出措辞无关。

[官方 MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)
