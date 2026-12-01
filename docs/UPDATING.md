# 平台接口变化时如何维护

2026-10-12 核验记录。此文件是适配流程，不是对外部接口永久有效的保证。**先只读验证，再在测试账号人工发布，最后发布正式内容。**

## 0. 固定升级基线

- 小红书参考：[`white0dew/XiaohongshuSkills`](https://github.com/white0dew/XiaohongshuSkills)，2026-10-11 HEAD `d79533e8f149b932a772e55bc229f8ef8acae35f`；本工程不是对其运行脚本的逐字镜像，维护者应比对变化再移植。
- 知乎 Publisher：[`content/zhihu/ZhihuPublisher`](https://github.com/zhihu/ZhihuPublisher)，2026-08-11 HEAD `97ca4224fc3d45033a1b8dc11a9d7e622a611295`；以 `zhihu-publish/reference/publish-openapi.md`、`publish-article.md`、`zhihu-validate/reference/conversion.md` 为契约。
- 知乎 MediaCloud：[`content/zhihu/zhihu-mediacloud-uploader`](https://github.com/zhihu/zhihu-mediacloud-uploader)，版本 0.1.5，2026-08-10 HEAD `c136afd14f64a824e479168b467727fca424dc5d`，已 pin 到 `config/zhihu-media-requirements.txt`；需要更新时主动改 commit，不能在生产环境中默默追踪 main 分支。
- 知乎数据平台：https://developer.zhihu.com/ ，用官方页面“用户的内容 API”核对 `GET /api/v1/user/contents`；其他创作者阅读统计 API 有不同权限，**本工程尚未实现**。
- `wxMoments`：https://github.com/claudemt/wxMoments，借鉴本机启动、紧凑 HTML/CSS、轻量浮窗；更新界面不应影响接口层。

## 1. 强制更新步骤

1. **备份**整个 `runtime/data.sqlite`、`runtime/zhihu-credentials.json`、`runtime/browser-profile/`（敏感数据，不外传）和 `content/xhs/`、`content/zhihu/`；停止运行中的服务。
2. 记录新旧对应项目的提交 SHA、API 响应契约和平台网页变化，并将变更写入本文末尾维护日志；遇到 401/403 先排查授权，**不要第一时间改选择器**。
3. 新建隔离测试账号或至少使用一篇不会影响正式内容的测试草稿。先运行：

   ```powershell
   runtime\.venv\Scripts\python.exe -m unittest discover -s tests -v
   runtime\.venv\Scripts\python.exe -m app.cli verify
   runtime\.venv\Scripts\python.exe -m app.cli verify --xhs-read
   runtime\.venv\Scripts\python.exe -m app.cli verify --zhihu-read
   ```

   只读检查均不触发发帖。`--xhs-read` / `--zhihu-read` 是显式访问平台的操作，账号未授权时允许失败，应与接口结构变更区分。
4. 为发现的 payload/DOM 变化添加**脱敏测试 fixture**（不可包含 Cookie、密钥、个人 ID、真实头像和私人正文）；对相应适配器写字段显式解析，避免利用 `dict.get(..., 0)` 悄悄掩盖缺失字段。
5. 再在用户本人确认后真实发**一篇**测试图文，并检查实际帖子存在、发布时间正确、ID 核对、趋势同步。测试通过后才升级用于个人正式笔记。
6. 任何未知提交结果都留 `pending`。不应自动反复点击“发布”或重新 POST 官方 Publisher。

## 2. 小红书 Creator 变动

**文件：** `app/platforms/xiaohongshu.py`。

| 操作 | 现行实现 | 变更检测点 |
|---|---|---|
| 浏览器启动 | `--remote-debugging-port`、独立 `runtime/browser-profile` | Chrome/Edge 启动参数；与本机端口冲突 |
| 登录校验 | `probe_login` → 三态 `authenticated`/`unauthenticated`/`unknown`；先读 www 页 `__INITIAL_STATE__`（兼容 `.value`/`._value`）与 Cookie，模糊时才 `deep=True` 开一次性标签页回落 `_probe_creator_page`；正向结果缓存 12 小时（`xhs_login_cache_ttl_hours`） | 不允许将网页 HTTP 200 判定为成功；必须解析授权数据结构。**传输错误/SPA 未就绪只能得 `unknown`，绝不可判为未登录**；负向结果不缓存 |
| 图文页 | `PUBLISH` + `div.creator-tab`、“上传图文” | 页签文案/DOM/国际版差异 |
| 图片上传 | `input[type="file"]` + `.img-preview-area .pr` | 每张文件输入是否被重置、预览数量是否异步增长 |
| 标题 | `div.d-input input` 等 | 字符长度、校验错误、用户输入是否真正写入 |
| 正文 | `div.tiptap.ProseMirror` / `div.ql-editor` | 富文本编辑器/事件模型更新 |
| 话题标签 | 文案末尾的纯 hashtag 行先被 `_strip_trailing_topics` 摘掉，再由 `_apply_topics` 逐个键入 `#标签` 并从 `#creator-editor-topic-container` 选第一条联想（`_TOPIC_OPTION_SELECTORS`） | 联想容器/选项选择器；编辑器改版后联想不出现。**失败必须降级**：已键入的标签留在正文里，绝不重敲（会重复）也不丢弃；`_apply_topics` 不得抛异常阻断发布 |
| 提交 | `.publish-page-publish-btn button.bg-red`、精确文本“发布” | 按钮可能不再同级或状态改变；不跳过二次确认 |
| 数据 | `/api/galaxy/creator/datacenter/note/analyze/list` | HTTP 成功/业务码、`data.note_infos`、`total`、`id`, `read_count`, `like_count` 等。**`406` 是签名/风控拒绝，不是登录失效**，不得据此要求重新登录 |
| 作品列表 | 上面接口 + CDP 抓页面自身已签名的 XHR；两者都空时回退 `https://www.xiaohongshu.com/user/profile/{user_id}` 的 `__INITIAL_STATE__.user.notes`（形状 `{notes:[[Feed…]], index}`，`modelType=='note'`）与 DOM 兜底 `a[href*='/explore/']`，id 正则 `/(?:explore|discovery/item)/([0-9a-zA-Z]{24})` | 主页兜底**不得输出任何指标键**（否则会把统计接口已取到的数据冲空）；必须记录 `inventory_status()` 并在界面标注「部分数据」 |
| 笔记评论 | `fetch_comments` 打开 `explore/{id}?xsec_token=…`，首选 `__INITIAL_STATE__.note.noteDetailMap[id].comments.list`，滚动若干次取后续页；状态里没有评论树时才回落抓渲染层 `.parent-comment` / `.comment-item`（与参考实现同款选择器，注意楼层本身也是第一个 `.comment-item`，回复从第 2 个起） | 评论树字段名（`likeCount`/`subComments`/`createTime`）；滚动容器 `.note-scroller` / `.comments-container`。**抓取结果没有 id 和时间，必须标 `partial`**；截断未读完也必须标 `partial`；评论正文一律以文本节点写入界面，禁止 `innerHTML` |

**定位建议：** 先运行 `python -m app.cli verify --xhs-read`。如果浏览器登录正确但 JSON schema 失败，暂时禁止“已发布统计自动关联”；在 Chrome DevTools Network 中查看自己账号、自己页面实际发起的请求以及请求/响应结构，在本地修复适配器。不要把实际 Cookie 和 Authorization 粘贴到 Issue 或日志。尽量使用平台自己的页面请求，而不是离线拼接不可验证签名。

**数据匹配：** 优先 `id`；缺失 ID 时只接受唯一、时间窗口合理的候选匹配。数据表不包含某篇作品不能推断“未发布”；可能因审核、权限、统计延时或列表范围不完整。页面必须显示“待确认”。

## 3. 知乎 Publisher 变动

**文件：** `app/platforms/zhihu.py`、`app/zhihu_content.py`。官方 [`publish-openapi.md`](https://github.com/zhihu/ZhihuPublisher/blob/main/zhihu-publish/reference/publish-openapi.md) 当前固定：

- `POST https://openapi.zhihu.com/openapi/publish`，JSON 顶层 `type=article`、`confirmed=true`、`confirm_note`、`content`。
- 签名字符串严格为 `app_key:{KEY}|ts:{SEC}|logid:{ID}|extra_info:{EXTRA}`，以 App Secret HMAC-SHA256 → Base64，Header 有 `X-App-Key`、`X-Timestamp`、`X-Log-Id`、`X-Extra-Info`、`X-Sign`。**空 `X-Extra-Info` 也必须发送**。
- 当前文章最小内容：`content.title`、`content.html`、`comment_permission=all`、`table_of_contents_enabled=false`；`status==0` 且 `data.content_token` / URL 匹配才能认为发布成功。仅凭 HTTP 200 不足以成功。
- 成功/失败 schema 发生变化时，先添加新的**脱敏** response fixture；不能在缺少有效 ID 时以标题猜测成功，更不应自动重试 POST。

更改 `zhihu_content.py` 要按官方 [`conversion.md`](https://github.com/zhihu/ZhihuPublisher/blob/main/zhihu-validate/reference/conversion.md) 逐项检查：h2/h3、表格结构、块公式与行内公式（`<img eeimg>`）、code block、带水印图片等。特别注意：**知乎文章正文不可引用 `file://` 或运行在 localhost 的临时图像地址**。

## 4. 知乎媒体上传变动

**文件：** `app/platforms/zhihu.py::_upload_image()` 以及 `config/zhihu-media-requirements.txt`。官方 SDK 目前导出 `mediacloud_uploader.client.MediaCloudUploader`、`upload_image(file_path=绝对路径, scene_name="article")`。

1. 先比较官方 SDK 新的 `UploadResponse`、`media_url.primary`、`media_meta.width/height`、`extra.watermark_image_key`、`extra.watermark_image_url.primary`；不要自己制造水印属性或根据 `media_key` 拼接 URL。
2. 安装更新依赖到隔离的临时 venv，运行 SDK 自带测试 + 本项目 `tests/test_contracts.py`、`tests/test_zhihu.py`；只在必要时升级 pinned SHA。
3. 确认图片大小/长边/总像素限制（当前官方文档：非 GIF ≤30MB、GIF ≤15MB、最长边≤16384px、像素总数≤2亿）。
4. 若图片上传完成但 HTML 生成不合法，必须停止文章 POST。错误在准备阶段发生，允许修复后重新操作；只有可能已经调用 Publish POST 时才进入待确认。

## 5. 知乎数据接口变动

**文件：** `app/platforms/zhihu.py::list_articles()`、`_extract_items()`。交叉核对的公开文档契约为（真实账号回包仍待验收）：Bearer Access Secret + `X-Request-Timestamp` 秒级；`ContentType=article`、`Limit ≤ 50`、`Offset`，响应 `Data.Items` + `Data.Paging`，字段 `ContentType`,`Url`,`CreatedAt`,`LikeCount`,`CommentCount`,`FavoriteCount`。这些是**自己的内容列表**，不是开放写接口。

若平台换分页字段（如 `NextOffset`）、计数字段或响应结构，更新 adapter 和测试；无法确认时返回错误、保留历史 SQLite 快照，不将 NULL 写成 0。不自动将其他用户的同名文章关联到本地笔记。

## 6. Python、前端、数据库升级

- Python 库：先在 `runtime/.venv` 的拷贝/新虚拟环境安装版本，再跑测试；`requirements.txt` 用兼容范围，**不同小版本之间仍须验证**。部署时可用 `pip freeze > runtime/installed-versions.txt` 仅做本地诊断（不要提交包含私人路径的冻结信息）。
- UI：`app/web/index.html` + `style.css` + `app.js`，无依赖安装/编译/外部网络。新增交互要支持键盘、编辑冲突防护、空数据提示，尽量复用原有弹窗与 toast，而不是新建 dashboard 模块。
- 数据库：只做兼容性迁移，不删除 `notes` / `zhihu_notes` 或原始快照。新增字段先允许 NULL，必要时添加显式迁移测试。先备份，再迁移；SQLite 迁移语句放进 Store 构造的 schema/migration 层，不散落在页面中。

## 7. 回归必测表

| 测试 | 不接平台 | 需要账号 |
|---|---|---|
| UTF-8 TXT、hashtags、小红书 PNG 排序、文案读写和冲突 | ✓ | — |
| 知乎 MD 图片引用位置、公式空白、HTML 标签、表格结构 | ✓ | — |
| Fake HTTP 请求签名、官方 JSON 业务错误、异常待确认 | ✓ | — |
| Chrome 仅打开页面不视作已登录 | ✓，mock | — |
| 小红书登录三态、正向缓存 TTL、浏览器/登录标签页单飞、主页兜底不冲空指标、空格账号不报「部分数据」（`tests/test_xhs_session.py`） | ✓，mock | — |
| 话题标签：末尾 hashtag 行摘除、联想命中转真话题、联想缺失时保留为文字且不重复键入（`tests/test_xhs_session.py::PublishTopicsTests`） | ✓，mock | — |
| 端口归属：占用端口的不是本程序的浏览器时拒绝复用/读取 | ✓，mock | 真机 `cdp_port_owner()` 应返回 `ours` |
| 评论：字段归一化、截断/抓取标 `partial`、无评论不标 `partial`、非法 ID 不开浏览器、接口透传 `xsec_token`、前端以文本渲染（`tests/test_xhs_session.py::CommentFetchTests`） | ✓，mock | — |
| 真实小红书扫码与数据只读 schema | — | ✓ |
| 真实知乎 Data Bearer GET | — | ✓ |
| 真实知乎 Publisher POST + 图片媒体属性 | — | ✓，需 Publisher 授权 |
| 真正已发布文章的跨天统计曲线 | 模拟数据 ✓ | 需多个采集时间点 |

## 维护日志（模板）

```
YYYY-MM-DD  | 平台 / 依赖 | upstream 旧SHA -> 新SHA
影响：某 selector/字段/响应变化
修改：adapter.py:函数名 + test_contracts.py:case
验证：离线 N 项通过 / 实际只读通过 / 测试发布通过 / 哪一项尚未验证
回滚：还原适配层代码和 pinned commit，保持 runtime/data.sqlite 不变
```


## 8. 批量队列和额度升级

详见 `docs/BATCH_PUBLISHING.md`。本地队列只负责调度，不包含绕过平台限制的逻辑。改平台适配器时必须保证 `before_submit()` 恰好在**不可逆提交操作前**执行一次；注意 HTTP 发送失败不一定意味着未提交；不可依据异常自动重试。修改 `publish_queue.py` 后运行 `tests/test_queue.py`，确认 24 小时限额、跨平台独立账本、暂停/继续、重启恢复及终止中任务的状态正确。


## 双平台门面和前端维护规则（统一版）

- `app/workspace.py` 是 HTTP/CLI/队列对平台服务的**唯一正常分发入口**；接口是 `backend`、`resolve`、`Platform.catalog/get/detail/timeline/publish/sync/sync_one/link/reset/online_ready`。
- `app/presentation.py` 定义两个平台共享的列表/详情字段：`uid, platform, folder, title, status, platform_id, url, published_at, modified_at, image_count, image_names, issue_count, issues, fingerprint, format, dirty, stats, last_captured_at, last_error`。新增数据指标先在 `STATS` 中规范化为可空值；不要分别修改前端两套模板。
- **绝对不要为了“统一”直接合并旧 `notes`、`zhihu_notes` 或历史快照 SQLite 表**。统一只发生在服务门面与返回 Schema 层，既有已发布 ID/采集历史保留原结构。更换底层表必须另写版本化迁移脚本与回滚测试。
- API 变更后从平台适配器开始修改：先用匿名化固定响应 fixture 写测试，再改 JSON 字段映射；最后运行 `python -m unittest discover -s tests -v`。
- 前端只维护 `app/web/index.html`、`app.js`、`style.css` **一套**列表和编辑器，平台差异来自响应中的 `format=markdown|text`。页面按钮文案只在事件对应动作中修改，不要新建两套前端。
- 刷新入口唯一：切换小红书或知乎后，点击“刷新”，仅同步该平台的本地目录、本人作品、账号资料（适用时）与可用互动指标。通过 `POST /api/refresh` 传 `platform: "xhs"|"zhihu"`；`/api/sync` 保留兼容别名。
- 与平台相关的能力变更（新增字段、账号验证、图文上传限制）必须在各自适配器修改，不应直接把页面选择器或 OAuth 签名代码塞进 `server.py`。


## 作品同步、本人资料、反向导出

新增适配器契约集中在 [REMOTE_IMPORT.md](REMOTE_IMPORT.md)。`app/remote.py` 管理远端索引及快照；`app/archive.py` 管理图片白名单、正文抓取和导回本地的事务。网页统一通过 `workspace.catalog()` 合并远端/本地记录。

若账号主页显示昵称但计数为空，不用估算或扫描其他用户主页补值；必须先核实创作者网页/本人主页的当前 DOM 与初始状态结构。
