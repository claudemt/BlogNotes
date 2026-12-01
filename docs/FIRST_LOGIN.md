# 第一次启动与账号接入

最后核查：2026-10-12。此文档仅介绍必要操作，网页本身保持最少文字。**没有账号授权就不能在本地替你完成平台授权。**

## 0. 安装

推荐 Windows 10/11、Python 3.11/3.12、Chrome/Edge 最新稳定版；Python 最低 3.10。解压到可写目录，不要放在 Program Files、OneDrive 自动共享文件夹或中文路径的临时压缩包内直接启动。必须先完全解压。

1. 安装 [Python](https://www.python.org/downloads/)（或 Python Launcher `py -3`）；在 PowerShell 运行 `py -3 --version`。建议安装 Git（知乎媒体上传 SDK 是 Git VCS 依赖）。
2. 双击 `start.bat`。程序运行 `app/serve.ps1`，创建 `runtime/.venv/`，首次自动安装基础依赖；有 Git 时自动安装知乎图片上传 SDK。启动后打开 `http://127.0.0.1:8767/`。终端输出均为英文，安装/失败详情在 `runtime/install.log`。`start.bat` 不要求管理员权限。
3. 若首次启动失败，程序会在浏览器打开英文错误报告，并写入 `runtime/install.log`。检查 Python 版本和网络后重新双击 `start.bat`，它会复用有效环境并重试缺失依赖。只有确认虚拟环境损坏时才备份并删除 `runtime/.venv`（不要删除整个 `runtime/`）。
4. 一般操作只通过网页进行。它不会自动替你“注册”任何平台账号。

## 1. 小红书：扫码登录

1. 安装 Chrome 或 Edge。若浏览器安装在非默认位置，复制 `config/config.example.json` 为 `config/config.json`，设置 `chrome_path` 为 `chrome.exe` 或 `msedge.exe` 的绝对路径。
2. 网页切换“小红书”→“账号”→“扫码登录”。程序使用**独立浏览器用户目录** `runtime/browser-profile/` 启动 Chrome，访问 `https://creator.xiaohongshu.com/`；不会复制日常浏览器的 Cookie。
3. 在**弹出的浏览器窗口**使用小红书 App 扫码并确认。如果页面要求手机号、创作者认证或人机验证，只在小红书的正常网页完成；此程序不尝试绕过安全验证。
4. 扫码后**无需再点任何按钮**：同一个任务会自动完成只读校验、同步本人主页的昵称、关注、粉丝、获赞与收藏，以及全部作品列表。也可以稍后回到网页点「账号 → 校验」或顶部「刷新」。仅启动浏览器不代表已登录。
5. 如果创作者中心已登录，但本人主页数据仍缺失，检查同一个独立浏览器窗口的小红书 **www 网页端** 是否已登录。本人 ID 优先直接取自创作者 Cookie（`x-user-id-creator.xiaohongshu.com`，不需要打开任何页面）；读不到时才回退网页版 `window.__INITIAL_STATE__.user.userInfo`（兼容 Vue 的 `.value` / `._value` 两种包装）。仅在能确认本人 ID 时抓取主页，否则留下空值。**不凭猜测生成账号数据**。
5. 可在本地终端运行 `runtime\.venv\Scripts\python.exe -m app.cli verify --xhs-read`。此项会打开一个**只读**页面并请求创作者中心一条数据以校验返回结构，不会发布。

常见问题：

| 现象 | 排查 |
|---|---|
| 没有弹出浏览器 | Chrome/Edge 路径不对；运行 `python -m app.cli verify` 先看浏览器检测，检查 CDP 端口 `config/config.json` |
| 浏览器窗口出现，但“验证”失败 | 创作者中心仍在登录页、二次验证未完成、数据接口权限不足、网站页面改版，查看 `runtime/logs/travelnotes.log` |
| `9222` 端口被别的程序占用 | 关闭冲突应用或在 `config/config.json` 中将 `cdp_port` 改成未占用端口；不要让本服务连接陌生的调试端口 |
| 首次扫码后再次要求扫码 | 不要删除 `runtime/browser-profile/`；尽量保持设备、网络、Chrome Profile 稳定，Cookie 仍可能正常过期 |
| “创作者中心数据接口发生变化” | 登录页可以正常但统计接口不兼容，按 `docs/UPDATING.md` 处理，**不要直接重发待确认笔记** |

本项目使用 **Playwright `connect_over_cdp`** 连接本机专用 Chrome，借鉴 [white0dew/XiaohongshuSkills](https://github.com/white0dew/XiaohongshuSkills)。前者依赖非公开网页结构，因此无法保证平台更新后永久可用。不要把登录成功与可发布、可读取统计混为一谈。

## 2. 知乎：分别配置发布与数据访问

知乎有两套**互不替代**的授权，且当前并非所有账号都有 Publisher 发布资格。

### 2.1 取得 Publisher 的两项凭证

1. 在知乎官网登录账号，打开**自己的个人主页**，例如 `https://www.zhihu.com/people/example`；其中的 `example` 是 `ZHIHU_OPENAPI_APP_KEY`（知乎用户 URLToken），不是密码。
2. 打开知乎官方 [Publisher 页面](https://www.zhihu.com/playground/zhihu-publisher)，按页面指引申请加入测试/授权；当前官方页面明确标注测试资格逐步开放。获得的开放平台访问密钥是 `ZHIHU_OPENAPI_APP_SECRET`。
3. 返回 TravelNotes →“知乎”→“账号”（旁边「帮助」直接打开上面步骤和网址）：在 App Key 输入自己的 URLToken，在 App Secret 输入授予的密钥，点“保存”。空白密钥字段会保留旧值。
4. 注意：**“发布凭证已填写”不是“发布权限已通过验证”**。官方没有在已查阅的 Publisher 资料中提供安全、无需发帖的权限探测 endpoint。因此发布权限只能在平台确认资格后，由你主动用一篇测试文章完成在线验收。

知乎推荐通用凭证文件是 `~/.zhihu/openapi-credentials.json`，也可配置 `ZHIHU_OPENAPI_APP_KEY`、`ZHIHU_OPENAPI_APP_SECRET` 环境变量。此工程读取顺序为“环境变量 > runtime/zhihu-credentials.json > ~/.zhihu/openapi-credentials.json”。如外部凭证文件和本地字段冲突，以当前读取优先级为准。

### 2.2 取得数据 Access Secret

1. 打开官方 [知乎数据开放平台](https://developer.zhihu.com/)，登录后进入个人中心，获取 **Access Secret**。
2. 在本地网页的“知乎 → 账号”填写 Access Secret。它用于 `GET /api/v1/user/contents` 的 Bearer 身份，不是 Publisher App Secret。
3. 在 PowerShell 运行：`runtime\.venv\Scripts\python.exe -m app.cli verify --zhihu-read`。此操作只读取你的内容列表最多一条，不发布、不编辑文章。
4. 即使只读验证通过，也只能说明“用户内容列表”接口可用，不代表账户已获 Publisher 发布许可。当前本项目可获的基础计数为点赞、收藏、评论；阅读量留空。

### 2.3 带图片的知乎文章

通常无需手工安装：`start.bat` 在检测到 Git 时自动安装官方 Python SDK。如果机器未安装 Git、SDK 自动安装失败或之后需要手动修复，可执行：

```powershell
runtime\.venv\Scripts\python.exe -m pip install -r config\zhihu-media-requirements.txt
```

此依赖固定到官方 GitHub 仓库特定提交，安装需要 Git；**SDK 安装失败不会阻塞本地服务启动，但知乎带图发布需先修复它**。使用 `MediaCloudUploader.upload_image(..., scene_name="article")` 得到图片 URL / 尺寸 / 水印字段后，才能生成知乎适配 HTML。媒体上传本身也需要 Publisher 同套授权。SDK 安装成功不代表权限已经取得。

## 3. 第一次实际发布

1. 在 `content/xhs/<笔记名>/` 写 `文案.txt` 和 `01.png`；在 `content/zhihu/<笔记名>/` 写 `文案.md`，可用 `![图](01.png)` 控制图片位置；也可在网页“新建”并编辑。
2. 先在网页的“预览”确认实际文字、标题、图片顺序，选择正确账号，再点“发布”并二次确认。
3. 发布成功后核实公开 URL 和对应笔记确实存在。**小红书**需要从创作者数据核对，结果可能暂时显示“待确认”；**知乎**必须收到 Publisher JSON `status=0` + 正式 `content_token` 和 URL。
4. 如果出现“待确认”，先点“对账”或到平台原生创作列表确认，不要直接“复位并重发”。只有确认未发出后才手工复位。

## 4. 账号或密钥安全

`runtime/` 包含 Cookie、账号配置、SQLite、临时文件和日志，不上传 Git、不放同步云盘、不共享给他人。不要将 App Secret、Access Secret、Cookie 或含密钥的诊断输出放在 Issue/聊天截图中。浏览器调试端口只允许本机访问。

权威资料（核查日期 2026-10-12）：
- 小红书 CDP 登录参考：https://github.com/white0dew/XiaohongshuSkills
- 知乎官方 Publisher：https://github.com/zhihu/ZhihuPublisher
- 知乎 Publisher 测试资格：https://www.zhihu.com/playground/zhihu-publisher
- 知乎 OpenAPI 凭证：https://github.com/zhihu/zhihu-mediacloud-uploader/blob/main/references/auth-info.md
- 知乎数据平台：https://developer.zhihu.com/


## 5. 批量发布前

两个平台分别完成上面的登录/授权、只读验证，先发一篇测试笔记并核对平台 ID/统计。确认没问题后再在“未发布”中勾选批次。应用初始发布额度为 **6 篇/滚动24h，最短间隔 60 分钟**，不是风控安全承诺。调整至每天最多30次的方法、平台限制与暂停/复位规则见 `docs/BATCH_PUBLISHING.md`；本地进程关闭后不会继续排程。

## 6. 已发布内容导回本地

在当前平台点顶部唯一的「刷新」，再切到「已发布」；远端有、文件夹里没有的旧作品显示「未导入」。打开点「导入」，或从列表点「导入全部」。小红书需要能打开图文详情和原图链接；知乎需要文章公开正文可以访问，用户内容 API 仅提供摘要，不能代替全文。更多见 [远端导入](REMOTE_IMPORT.md)。


## 旧页面或登录页反复出现（重要）

* **旧页面没有「刷新」**：先关闭此前打开的 TravelNotes 终端窗口和进程，再从当前工程根目录运行 `start.bat`。新版会校验当前服务进程的项目绝对路径和源码版本；若端口 `8767` 被旧版占用，会显示英文错误而不会打开旧界面。网页 HTML、JS、CSS 均设置为不缓存，并自动附加构建版本号。
* **登录循环**：`账号 → 登录` 会先读取登录态；已登录则直接同步，不再跳转。创作者统计接口失效被视为“无法确认”，不会强制重新登录。只有**明确未登录**才打开一次登录窗口，且同一时刻只保留一个登录任务：连点「登录」只会进入正在进行的那个任务，不会再开窗口。
* **只弹出一个浏览器窗口**：专用浏览器按 `cdp_port` 复用。端口已开就直接连；若上一次启动还在进行中（45 秒宽限窗口）则等待端口就绪，而不是再启动一个。后台刷新和只读校验**不会**自行启动浏览器，只有「账号 → 登录」和发布才会。
* **用日常浏览器登录过，但工具仍显示未登录**：项目独立保存账号会话于 `runtime/browser-profile/`。请在工具启动的 Chrome/Edge 窗口中登录；不需要、也不应手动复制 Cookie。
* **网页显示已登录但粉丝数为空**：创作者登录与普通网页版的账号状态、个人主页结构可能不一致。先确保独立浏览器中能正常访问本人小红书主页，然后再「刷新」。仅资料缺失不应导致要求重新登录。
* **作品列表显示「部分数据」**：创作者中心的统计接口可能返回 `406`（签名/风控拒绝，**不是登录失效**）。此时工具改从网页版个人主页取作品列表，只能拿到标题、封面和链接，互动数字（浏览/点赞等）暂不可用，界面会明确标注「部分数据」。已有笔记的互动数字不会被清空。
* **登录状态未知**：该状态通常是网络失败或上游接口结构变更，不等同于 Cookie 失效。**未知只表示“这次没读到”，不会让已确认的登录掉线**：近期校验成功的记录会在 12 小时内直接复用（可用 `config/config.json` 的 `xhs_login_cache_ttl_hours` 调整，0 关闭）。看 `runtime/logs/travelnotes.log`，先使用「校验」，再按 `UPDATING.md` 核对平台接口。不必删除 `runtime/browser-profile/`。
