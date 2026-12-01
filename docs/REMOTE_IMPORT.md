# 已发布作品同步与反向导入

验证记录：2026-10-12。接口行为可能随网站变化；本项目未在用户真实账号上完成在线导入。**作品索引同步 ≠ 全文和图片已完整导出**。

## 界面操作

先选择**小红书**或**知乎**，点击唯一的「刷新」：应用扫描本平台本地目录，再同步本人的远端作品列表和可用统计。返回列表里的远端旧作品统一显示「已发布 · 未导入」。

打开一篇旧作品，点「导入」，可从页面拉取全文和图片并在本平台目录创建新笔记文件夹；已发布列表的「导入全部」会逐篇操作。**绝不覆盖已有本地正文和图片**，如果远端内容不完整则报错并保持为「未导入」。导入的本地作品记录会标记为已发布，绑定原平台文章 ID，保留当时的统计快照。更新远端统计和更新原文是不同的操作；不会对平台已发布文章执行覆盖写入。

已在本地的作品只更新统计，不反向覆盖人工编辑的文案。平台历史作品列表不保证包含已删除、私密、权限受限的内容；同步失败不会清除已缓存的远端目录。

## 小红书

- **本人作品索引**：`app/platforms/xiaohongshu.py:list_published()` 读取登录用户创作者中心 `/new/note-manager` 的网络请求响应 `.../api/galaxy/v2/creator/note/user/posted`，提取作品 ID、标题、发布时间、`xsec_token`。该接口是网页内部接口，不是承诺稳定的开放 API。
- **文章统计**：`list_statistics()` 通过创作者中心数据分析页面原生带 Cookie 请求提取曝光/阅读/点赞等指标。两个列表用文章 ID 合并，保留有统计而无本地素材的作品。
- **账号信息**：`profile_snapshot()` 尝试先访问 `/user/me`；未重定向时只读取**登录本人**的 `window.__INITIAL_STATE__.user.userInfo` 获取用户 ID，再打开 `/user/profile/<ID>`。昵称、关注、粉丝、获赞与收藏来自本人主页的结构化数据及计数 DOM。不能校验本人身份时停止，不从搜索/推荐页猜测。该页面的网页版和创作者中心可能需要分别登录。
- **完整正文**：`fetch_full_note()` 在笔记页读取 `window.__INITIAL_STATE__.note.noteDetailMap[ID].note` 的 `desc` 和 `imageList`。只能导入图文，视频/动图不转换为静态图片，需人工处理。

## 知乎

- **本人作品索引和基础互动**：持有数据开放平台的 `ZHIHU_ACCESS_SECRET` 后，`GET https://developer.zhihu.com/api/v1/user/contents?ContentType=article...` 返回自有文章的 URL、标题、发布时间、赞/收藏/评论、摘要。这个 API **不提供可直接用于完整归档的正文 HTML**，也不能据此推出阅读量。
- **完整正文**：`app/archive.py:_fetch_zhihu_article()` 只从 `https://zhuanlan.zhihu.com/p/<ID>` 的实际文章正文容器读取 HTML，再转换为 Markdown，提取图片到 `01.png` 等。公式 `<img eeimg>` 尝试还原 LaTeX；引用、复杂富媒体、交互组件、特殊表格不承诺无损回转。正文区域缺失即停止，**严禁用摘要充当正文**。
- **图片**：只接受受信任的 `*.zhimg.com` / `*.xhscdn.com` 等图片来源的 HTTPS 直链，拒绝跳转与外部域名，限定文件大小、图片数量和像素；导入 PNG 之后才写入正文文件。

## 文件安全与失败策略

`app/archive.py` 在 `runtime/import-staging/` 组装文章、校验媒体后再迁入 `content/xhs/<目录>/` 或 `content/zhihu/<目录>/`；失败不覆盖同名目录，不创建貌似完整的正文。图片引用依次转换为平铺 `01.png`、`02.png`。远端索引保存在 SQLite 的 `remote_posts`，历史互动数据在 `remote_snapshots`，原有发布与统计表无需迁移。

## 接口更新时

1. 先运行 `python -m unittest discover -s tests -v`，确认离线测试未回归；再通过只读诊断验证授权。
2. **小红书页面调整**：浏览创作者中心正常“作品管理”页，对照响应体 `data.notes`，再检查 `list_published()`；**本人主页**调整只修改 `profile_snapshot()`；笔记详情调整只修改 `fetch_full_note()`。
3. **知乎 API**：先核对官方平台 `user/contents` 的字段、分页和权限；若文章正文选择器变化，修改 `_fetch_zhihu_article()`，不能改为保存 Summary。
4. 如果图像 URL 来源、Content-Type、权限发生变化，修改 `archive.py` 的白名单并写入来源明确的回归测试，不能随意删除验证。
5. 保持 `remote_posts` 的 `(platform, remote_id)` 唯一键、用户目录的非覆盖策略、失败/未知的区分。接口故障只影响远端功能，不应阻止本地 TXT/MD 编辑。

源码参考：<https://github.com/white0dew/XiaohongshuSkills>、<https://github.com/SingularGuyLeBorn/xhs-analytics>、<https://github.com/zhihu/ZhihuPublisher>、<https://developer.zhihu.com/>。
