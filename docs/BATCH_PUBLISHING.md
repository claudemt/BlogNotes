# 批量发布与刷新

核查日期：2026-10-12。**系统不保证每天 30 篇不会触发风控。** 小红书创作者中心的网页登录/发布/数据采集不属于已普遍开放的官方写笔记 OpenAPI；无论发文间隔怎样设置，平台都可能限制登录、发布、内容或账号。知乎 Publisher 的公开规范描述了每天至多 50 次的 Skill 发布限额及 429 响应，但这个限额也**不是**“50 次内不会触发风控”的保证。参见文末资料。

## 操作

首页选择“小红书”或“知乎”→“未发布”→勾选笔记（或“全选”）→“批量发布”。一次最多加入 30 篇，弹窗会显示当前本地额度、间隔，确认后建立 SQLite 队列。发布前必须先在各自平台完成登录/凭证配置，并用**一篇测试笔记**验证发布成功；切勿第一次就直接提交 30 篇。

每个平台只能同时存在一个未完成批次。任务后台**串行**运行，每次只提交一篇；运行中可以“暂停”或“终止”，**正在提交中的当前篇不会被强制中断**。运行期间网页可以关闭，**但本地服务必须保持运行**；服务关闭后不会后台定时发布。若进程在单篇操作中断，重启后该项被标记为“需核对”，全批自动暂停，禁止盲目再次提交。

遇到 API 限流、登录失效、内容校验失败、验证码/人工确认、网站改版、网络超时、提交结果不明等情形时，当前批次暂停。**程序没有自动重试、代理轮换、验证码绕过、指纹伪装或随机对抗机制。** 已发布笔记只在验证实际平台 ID 后变更状态；对于“待确认”应先查看平台作品列表并对账，确定未发布后才能手工复位；在批次中点“跳过”不会重新发布该笔记。

## 本地限额

所有提交操作（包括单篇手动发布、CLI 和批量任务）使用同一个本地额度账本，按平台分别统计。额度不是官方批准、风控模型或安全阈值，仅用于限制本程序发起的请求：

| 配置 | 默认 | 说明 |
|---|---:|---|
| `daily_publish_limit` | `6` | **滚动 24 小时**每个平台最多尝试多少次，硬上限 30 |
| `publish_min_interval_minutes` | `60` | 同一平台两次尝试之间的最短分钟数，下限 10 |
| `sync_interval_hours` | `6` | 已发布指标自动同步周期，非发文频率 |

调整方法：复制 `config/config.example.json` 为 `config/config.json`，修改两个发布参数，重启服务。例如，要使队列**技术上允许**滚动 24 小时至多 30 次：

```json
{
  "daily_publish_limit": 30,
  "publish_min_interval_minutes": 48
}
```

这里的 48 分钟仅是数学上容纳 30 次提交的间隔示例，**不是经平台认可的安全间隔，也不建议作为新账号的默认策略**。实际还会受到每篇上传耗时、内容审核、账号状态、平台限流、机器重启、网络等影响；24 小时内不保证全部完成。修改后应循序验证账号实际可用性，遇到任何警告立即暂停，而不是缩小间隔。

尝试次数保守计入：只要进入可能发送出版请求的步骤，就计为一次尝试，即使随后超时也不会扣回。历史记录保存在 `runtime/publish_queue.sqlite`，重启保留；清除该文件来刷新额度不代表平台限额重置，也不应该这样操作。30 是应用本地的硬上限，不是已证实的官方上限。**不要把限额值作为规避账号风控的策略。**

## 刷新

| 入口 | 结果 |
|---|---|
| “重扫” | 只读本地 `content/xhs/` 或 `content/zhihu/` 文件、重新解析文案图片和本地数据库，不触网 |
| “刷新” | 重扫当前选定平台的文件夹、本人作品目录、可用互动数据，并尝试对账待确认的小红书笔记 |
| “全部 + 刷新” | 依次重扫两个平台并尝试各自线上数据同步；未授权的一方跳过，另一方可继续 |
| 已发布笔记详情“更新数据” | 更新这篇笔记相关的已授权平台数据，保留历史 SQLite 快照；小红书受当前官方页面列表接口形式限制，可能会读取该账号的作品统计列表 |
| “账号 → 验证” | 小红书只读登录探测，**不发布**；知乎分别通过凭证状态与 `python -m app.cli verify --zhihu-read` 验证数据授权 |

刷新期间另一个发文任务已占用浏览器时，操作会提示后台忙；不允许多个发布或抓取任务同时争用登录态页面。**刷新不是远程更新已发布文案**。知乎的阅读数及未授权创作指标保持空值，不用 0 填充。

## 数据与维护

- `app/publish_queue.py`：SQLite 队列和尝试流水、滚动 24h/最短间隔、数据库并发锁；新增数据列时注意保留旧表。
- `app/batch_service.py`：只负责队列调度与停止条件，不直接访问平台；发布适配器必须始终由 `service.publish_one()` 或 `zhihu_service.publish_one()` 调用。
- `app/platforms/xiaohongshu.py`：在点击发布按钮的前一刻调用 `before_submit()`；不得提前标记待确认，也不能在超时后自动补发。
- `app/platforms/zhihu.py`：Publisher 官方 POST 前调用 `before_submit()`；仅按官方 JSON 业务状态判断，HTTP 200 不能代替成功。
- `app/server.py`：`POST /api/refresh`、`POST /api/notes/{uid}/sync`、`GET /api/batches`、`POST /api/batches`、`POST /api/batches/{id}/pause|resume|stop`、`POST /api/batches/{id}/skip`、`GET /api/publish-policy`。
- `app/web/`：前端原生文件；没有独立 Web 构建产物。队列视图从 `/api/batches` 刷新，不读取/写入 SQLite 文件本身。

如果小红书统计接口或发布按钮变动，先运行 `python -m app.cli verify --xhs-read`，对比上游 `white0dew/XiaohongshuSkills` 的选择器变化，使用脱敏测试响应补足契约测试；**不能**通过连续重试探测失效发布按钮。知乎 Publisher 的 schema 以其官方仓库发布文档为准。使用 `python -m unittest discover -s tests -v`、`node --check app/web/app.js` 和 `python tests/smoke/ui_smoke.py` 检查变化。

资料：
- 小红书官方授权 Scope：https://openaccount.xiaohongshu.com/docs/scope （截至核查时 `write_notes` 为规划中）
- 小红书 CDP 上游风险声明：https://github.com/white0dew/XiaohongshuSkills
- 知乎 Publisher 公开发布规范：https://github.com/zhihu/ZhihuPublisher/blob/main/zhihu-publish/reference/publish-openapi.md
- 知乎 Publisher 测试资格：https://www.zhihu.com/playground/zhihu-publisher
