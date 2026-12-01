# 技术架构与内部协议

适用版本：本次审计后的 TravelNotes；2026-10-12。本文为维护者写，前端不展示冗长指引。

## 1. 设计边界

- Windows-first 单进程个人工具，`start.bat` → `app/serve.ps1` → `app.launch` → Uvicorn/FastAPI；网页本身无构建步骤、无云端服务。无 AI 服务、定时 SaaS、平台账号代管。
- 内容权威源：`content/xhs/<slug>/文案.txt`、`content/zhihu/<slug>/文案.md` 和同目录编号图片；平台发布状态、数据历史、密钥和转换缓存均放 `runtime/`。
- **网页可编辑未发布及已发布的本地正文**；已发布原帖的远程编辑接口**未实现**，界面“更新数据”指**同步互动统计**，不是覆盖远端原文。
- 发布是非幂等外部写操作：客户端只允许用户明确确认；超时/数据不明不得自动重试；必须保留 `pending` 并等待平台对账。

## 2. 依赖与选择理由

| 技术 | 用途 | 生命周期 / 注意事项 |
|---|---|---|
| Python 3.10+ | 服务与 CLI | 建议 3.11/3.12，管理 `runtime/.venv` |
| FastAPI + Uvicorn + Pydantic | REST API、上传、任务查询 | `app/server.py` 仅做校验与路由，不实现平台逻辑；依赖锁范围见 requirements |
| HTML + 原生 JS/CSS | 单页编辑器、笔记列表、简单趋势 SVG | `app/web/` 没有构建或网络 CDN；保留 wxMoments 式紧凑 UI |
| SQLite (sqlite3) | 发布状态、统计快照、关联信息 | `app/storage.py` 管小红书与共享状态；`app/zhihu_store.py` 管知乎独立表 |
| Playwright Sync API (CDP) | 小红书 Chrome 页面读写 | `app/platforms/xiaohongshu.py`，页面 DOM/私有统计 JSON 随网站变化 |
| HTTPX + HMAC-SHA256 | 知乎 Publisher POST 与 Bearer GET | `app/platforms/zhihu.py`，分离双套身份，不通过第三方代理 |
| Pillow + pillow-heif | 图片格式转换与读取 | `app/media.py`、`app/editor.py`；自动缓存与手工转换是不同操作 |
| markdown-it-py + mdit-py-plugins | 知乎 MD → 知乎文章 HTML / 预览 | `app/zhihu_content.py`；关闭源 HTML；特殊富文本按知乎官方规范单独渲染 |
| zhihu-mediacloud-uploader 0.1.5 (可选) | 官方图片上传 + 返回媒体属性 | 仅带图知乎文章用；Windows 首次启动有 Git 时自动安装，Git 提交锁定在 `config/zhihu-media-requirements.txt` |

## 3. 模块所有权

```text
start.bat / app/serve.ps1       依赖指纹、窗口启动、loopback Web 服务
app/cli.py  命令行入口、只读验收
app/server.py                 本地 HTTP、Origin 防护、静态页面、任务调度
app/workspace.py              统一双平台门面：查询、发布、刷新、关联与 UID 解析
app/presentation.py           笔记列表/详情返回模型与空值规范化
app/jobs.py                   同时只运行一个发布/同步任务，有限历史与日志
app/content.py                小红书 TXT、图片编号、hashtag、结构问题
app/zhihu_content.py          知乎 MD、图片引用、富文本序列化
app/editor.py                 新建、乐观锁写回、上传、转换及回收站
app/media.py                  小红书发布用 PNG 临时生成与缓存
app/service.py                小红书目录/状态/发布/对账/数据快照（只在门面下调用）
app/zhihu_service.py          知乎目录/状态/发布/统计/旧文章关联（只在门面下调用）
app/storage.py                SQLite: notes, snapshots, meta
app/zhihu_store.py            SQLite: zhihu_notes, zhihu_snapshots
app/platforms/xiaohongshu.py  隔离 Chrome/CDP/DOM/Creator JSON
app/platforms/zhihu.py        隔离官方 Publish OpenAPI、MediaCloud 与 user/contents
app/web/                     列表、对话框、编辑器、统计 SVG
config/                       配置、依赖；禁止存实际凭证
runtime/                      实际密钥、登录 Profile、db、文件缓存、日志
```

普通平台升级只应修改 `platforms/` 适配器及相应契约测试；新平台增加 `workspace.PLATFORMS` 条目和独立操作实现；**不得把变更直接散落到 FastAPI 路由或网页状态机中**。

## 4. 发布状态机（最重要）

`draft -> pending -> published`；同步或网络结果不明保持 `pending`，不可从此状态自动重发。小红书在即将点击不可逆发布按钮前，通过 `before_submit` 才置 `pending`；此前浏览器启动、登录验证或图片上传失败仍保持草稿。点击后的未知结果必须核对，不能自动重试。知乎准备与媒体上传可先进行，真正 POST 前通过 `before_submit` 写入 `pending`；确定的媒体预处理失败仍保留 `draft`。知乎返回 JSON `status!=0` 代表可确认的拒绝（`KnownReject`），返回 `draft`；超时、非 JSON 或缺失可确认 ID 保持 `pending`。

同步以平台 ID 为最高优先匹配。小红书若暂时没有 ID，只有同标题、相近发布时间且候选**唯一**时才尝试关联。知乎通过正式文章 URL 的 ID 匹配。**任何未确认的自动匹配不得直接写入 `published`。**

`published_hash` 是提交时快照，之后本地内容变动显示 `dirty`，但不自动修改远端。

## 5. SQLite 数据与时间

`notes` / `zhihu_notes` 保存本地文件夹、平台 ID、发布时间、状态等。`snapshots` / `zhihu_snapshots` 按 UTC ISO `captured_at` 保存每次采样的原始累计指标。NULL 代表“没有数据”，0 才代表“平台明确返回数值 0”；不要用默认 0 代替缺失。趋势线基于真实采样点；区间增量只计算相邻采样差值，不是平台提供的小时增量。跨不同时段缺采样需要在展示层保持真实时间比例。

已发布排序：真实 `published_at` 降序；草稿排序：本地文件修改时间降序；平台接口返回的历史旧文章必须主动执行“关联已有”核对，不能仅凭同名自动绑定。

## 6. 本地 API (开发者契约)

| HTTP | Path | 语义 |
|---|---|---|
| GET | `/api/notes?platform=xhs\|zhihu` | 扫描并列出 |
| GET | `/api/notes/{uid}` | 解析正文、图片、状态 |
| GET | `/api/notes/{uid}/images/{index}` | 本地图像响应 |
| GET | `/api/notes/{uid}/trend` | 单篇历史时间点 |
| POST | `/api/notes` | 创建空笔记 |
| PUT | `/api/notes/{uid}/body` | 文本乐观锁，`expected_hash` 防覆盖 |
| POST | `/api/notes/{uid}/images` | 单图片上传，最大 25MiB |
| POST | `/api/notes/{uid}/convert` | 单图转 PNG，备份原文件；知乎引用改名 |
| POST | `/api/notes/{uid}/publish` | 提交后台任务；**会向平台实际发布** |
| POST | `/api/refresh` | 统一刷新；传 `platform=xhs/zhihu/all`，重扫目录并采集可用数据 |
| POST | `/api/sync` | 与 `/api/refresh` 同处理函数，兼容旧客户端 |
| POST | `/api/notes/{uid}/sync` | 该笔记统计更新；知乎单篇查询，小红书触发平台作品列表更新 |
| POST | `/api/notes/{uid}/link` | 验证远端文章确实存在后手工关联 |
| POST | `/api/notes/{uid}/reset` | 待确认状态下用户确认未发布后手工复位 |
| GET | `/api/tasks/{job_id}` | 查询后台任务状态 |
| GET | `/api/account?platform=...` | 配置/本机浏览器状态，不公开凭证 |
| POST | `/api/account/xhs/login` / `check` | 打开二维码登录 / 只读校验 |
| POST | `/api/account/zhihu/credentials` | 保密写入账号配置（仅本机） |

`app/server.py` 中也有 `open-folder` 等便捷接口，不能接受任意用户路径任意打开/写入。服务绑定 `127.0.0.1`，跨站 mutation 校验 Origin + Fetch Metadata，静态资源完全本地，CSP 禁止外部脚本。

## 7. 日志与安全

- 后台 `app/jobs.py` 每次任务只保存有限条状态，主要长期日志是 `runtime/logs/travelnotes.log`；**日志不得打印 Authorization、Cookie、App Secret、签名、完整响应凭证**。
- `runtime/zhihu-credentials.json` 是明文、文件权限收敛的单用户凭证文件；Linux 创建模式为 `0600`，Windows 继承当前文件夹 ACL。若运行在多人电脑，需要特别检查 `runtime/` 目录 ACL。
- 独立 Chrome Profile 可能包含平台身份凭证，备份时应按敏感信息处理。
- 不使用平台反爬绕过、Captcha 自动求解、代理轮换、远程浏览器共享。

## 8. 数据流简图

`content/xhs/ + content/zhihu/` → 扫描与解析 → FastAPI/原生前端 → 服务层 (`service/zhihu_service`) → 独立平台适配器 → Creator 或官方 OpenAPI；平台返回统计 → 正规化快照 SQLite → 单篇 SVG 曲线。

参考库：`claudemt/wxMoments`（交互/启动风格）、`white0dew/XiaohongshuSkills`（CDP Selector/数据列表）、`SingularGuyLeBorn/xhs-analytics`（浏览器捕获与统计）、`DeanThompson/xhs-trail`（SQLite 趋势设计）、知乎官方两个仓库。借鉴设计与契约，**没有整段拷贝其未明确授权的代码**；详见根目录 `LICENSE` 和 `docs/UPDATING.md`。


## 批量发布（2026-10-12）

`app/publish_queue.py` 持有独立的 `runtime/publish_queue.sqlite`，两表记录 batch/item、attempt。`app/batch_service.py` 在每次 tick 时判断全局 JobManager 与本地额度，然后只 claim 一篇并调用对应平台已有的 `publish_one`。不存在第二套发文 HTTP 请求。

`before_submit()` 是不可逆动作前唯一的配额预约与待确认状态写入点：小红书在点击发布按钮前；知乎在官方 Publisher POST 前。上传图片、渲染或登录准备失败，不会误写为已提交。网络超时、响应不明、风控提示会让本批进入 `paused/attention`；重启对 `processing` 条目进入相同状态。`pause` 不会打断在途 POST，`stop` 只终止未提交的后续条目。

本地策略默认 `daily_publish_limit=6`（滚动 24h，最大允许配置为 30）与 `publish_min_interval_minutes=60`，可在 `config/config.json` 修改。计数限速不是平台担保，详见 `docs/BATCH_PUBLISHING.md`。

统一刷新 API：`POST /api/refresh`（仅当前所选的 `xhs` 或 `zhihu`；同时扫描本地目录、同步远端作品和可用数据）；`POST /api/notes/{uid}/sync`（单篇）；`GET /api/publish-policy?platform=xhs|zhihu`；`GET/POST /api/batches`；`POST /api/batches/{id}/pause|resume|stop`；`POST /api/batches/{id}/skip`。浏览器入口仍仅绑定 localhost。


### 远端作品目录及导入

- `app/remote.py`：`remote_posts`/`remote_snapshots`，用平台和平台作品 ID 作组合主键。页面 `GET /api/notes` 合并本地发布表与远端目录；远端仅有索引/摘要，`remote_only=true`。
- `app/archive.py`：`POST /api/import` 和 `POST /api/import-all` 从本人作品列表导出完整文章与原图，先在临时目录校验，再非覆盖式搬运到平台 `content/xhs/` 或 `content/zhihu/`；不做不可靠的远端全文覆盖。
- `GET /api/account?platform=xhs`：本地最近一次账户快照 `profile`，字段 `nickname/following/followers/liked_collected/captured_at`；不存在则留空。登录确认后后台尝试刷新资料，失败不会编造。
- 完整协议边界见 [REMOTE_IMPORT.md](REMOTE_IMPORT.md)。
