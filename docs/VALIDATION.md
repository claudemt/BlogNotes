# 验证范围与可信程度（2026-10-12）

本项目的“测试通过”只表示**已执行对应的本地测试**。没有账号凭证与平台发布许可，就不能声称已经完成真实在线端到端验收。

| 能力 | 检查类型 | 验证结论 |
|---|---|---|
| 两类文件夹识别，TXT/MD，hashtag，编号与冲突 | 本地单元测试 | 已测 |
| 图片缓存 PNG、编辑器单张转换与原件备份、正文引用更新 | 本地/ASGI 测试 | 已测 |
| FastAPI 预览、保存冲突 409、跨站 POST 拦截 | TestClient | 已测 |
| 浏览器页面/编辑器/双标签列表 | Headless Chromium + 模拟 fetch，`tests/smoke/ui_smoke.py` | 已测：切换平台列表、打开编辑器、无 JS pageerror；在线 HTTP 联调因测试环境浏览器限制未测 |
| SVG 图表脚本语法 | Node `--check`、本地 SVG | JS 语法已测，真实数据趋势仍需在线人工核对 |
| SQLite 计数快照、NULL 与 0、趋势查询 | 本地数据库测试 | 已测 |
| 小红书页面 HTTP 200 不代表账号登录 | Mock 浏览器协议测试 | 已测 |
| 小红书扫码、登录 Cookie 生命周期、创作者真实数据字段 | Live CDP | **未测，需要自己的账号** |
| 小红书发布后的实际 ID / 审核 / 分发 | Live 发布 | **未测，需要自己的账号** |
| 知乎 Publish HMAC-SHA256 字节输入与响应校验 | Mock HTTP | 已测 |
| 知乎上传前失败不设置“提交中”标志 | Mock SDK | 已测 |
| 知乎 OpenAPI Publisher 权限、实际图文发布 | Live POST | **未测，需要官方授权** |
| 知乎 `user/contents` Bearer 数据列和权限 | 文档核对/Mock | 实时**未测**；可执行 `python -m app.cli verify --zhihu-read` |
| 更改线上已发布文章的远程原文 | 尚无确认可用的写接口 | **不支持** |
| 阅读/曝光的知乎创作者私有趋势 API | 未验证授权 | **不显示伪数据** |

### 离线验证

```powershell
runtime\.venv\Scripts\python.exe -m unittest discover -s tests -v
runtime\.venv\Scripts\python.exe -m compileall -q app
node --check app/web/app.js
python tests/smoke/ui_smoke.py  # 需 Chromium，完全模拟数据；截图写到 runtime/ui-smoke.png
```

### 在线只读验证（用户主动运行）

```powershell
runtime\.venv\Scripts\python.exe -m app.cli verify --xhs-read
runtime\.venv\Scripts\python.exe -m app.cli verify --zhihu-read
```

有任何成功/失败不符合预期，请优先报告“操作 + 错误类别 + 脱敏后的响应 schema + 代码版本”，不要分享浏览器 Profile、Access Secret、签名或 Cookie。


## 2026-10-12 批量队列和刷新补充

新增离线用例覆盖：单平台 24h 上限、最短提交间隔、30 次硬上限、跨平台独立计数、队列持久化、进程中断后的待核对状态、终止时不恢复、API 输入验证、跨站请求拒绝、按钮点击前准备失败不产生 pending。完整自动化测试见 `python -m unittest discover -s tests -v`。Chromium 使用模拟 API 验证批量复选框/全选、列表、详情、页面脚本无异常。**未通过真实账号做 30 篇批量压力测试，也不应以批量压力测试来寻找风控边界。**


### 统一门面补充验证

- `tests/test_workspace.py` 使用两套独立临时工作区和 SQLite 存储，校验 XHS 与知乎列表 Schema 完全相同、按 UID 路由详情和趋势、跨平台同名目录不冲突、Markdown 预览与图片响应可用。
- 自动验证“刷新”只有一个页面入口，旧 `/api/sync` 保留同处理逻辑，无效平台拒绝。
- 真实站点登录、发帖和高频批量发布均未在线复测，不能据离线测试声明没有平台风控风险。

### 本轮复核（2026-10-12）

- 49 项离线单元/HTTP 回归测试全部通过，包含统一门面、两个平台同名笔记、文件编辑、图片、统计、发布异常和发布队列。
- `python tests/smoke/ui_smoke.py` 在 Chromium 中使用虚构 API 响应测试小红书/知乎标签、草稿编辑、知乎预览及本地刷新，不会向两家平台发送网络请求。
- `python tests/smoke/integration_smoke.py` 在临时目录中启动真实 Uvicorn，并通过 HTTP 请求验证两个平台的本地目录扫描；当前 CI 容器阻止 Chromium 访问 loopback，故**未**声称完成“真实 HTTP + 浏览器”联合测试。Windows 本机可再次运行该命令进行完整验证。
- `python -m app.cli verify`、`node --check app/web/app.js`、`python -m compileall -q app` 均通过；知乎可选 MediaCloud SDK 在当前环境未安装。
- 两平台真实账号发布、远端统计读数、限额压力测试仍然需要账号授权及平台实测。

### 启动器与根目录验收（当前轮次）

- Windows 启动器现为 `start.bat → app/serve.ps1 → app/launch.py`。首次创建 `runtime/.venv`，按 requirements SHA-256 + Python 版本增量安装并执行 `pip check`。有 Git 时尝试安装可选知乎媒体 SDK；失败保留英文警告和本地日志。
- 命令行整合到 `python -m app.cli`；所有提示文字和错误类别使用英文，网页依旧保留中文。
- 根目录不再携带 `publish.py`、`sync.py`、`verify.py`、`start.sh`、`tools/`、`docs/`；对应入口、文档和测试分别移入 `app/`、`docs/`、`tests/smoke/`。
- 当前测试环境是 Linux，**没有执行原生 Windows PowerShell 或首次 pip 安装的端到端验证**。交付后的第一步是 Windows 首次启动、第二次启动、缺 Git 启动、SDK 失败降级和英文错误页人工验收。


## 2026-10-12 远端目录及导入更新

增加自有远端记录、只读统计快照、账户资料归一化、URL/媒体白名单、知乎全文容器校验、PNG 与文案路径转换等测试；新增前端「帮助」和顶部横幅的 Chromium 模拟测试。仍没有本人实际 XHS / Zhihu 账号凭证，因此没有将在线账号信息同步、旧文章全量导入宣称为已通过在线验收。必须在首次登录后逐个来源、字段核对，尤其是小红书的 `user/me` 跳转和 `creator/note/user/posted` 作品列表 API。


### 登录与旧版进程缺陷回归

新增 `tests/test_login_and_frontend_fixes.py`：覆盖统计接口改版不触发重新扫码、统计失败但作品列表正常时判为已登录、服务端登录时不会再次开启登录窗口、只打开一次登录页、HTML 真正返回「刷新」、静态文件禁用缓存，以及启动器拒绝旧工程/旧版本端口复用。真实平台扫码与 Windows PowerShell 运行仍需要用户本机验证。Chromium 直接导航 `127.0.0.1` 在此执行环境被系统策略拦截，不能以此宣称完成在线浏览器-HTTP 联调。
