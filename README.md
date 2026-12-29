<p align="center">
  <img src="app/src/main/res/drawable-nodpi/ktv_logo.png" width="128" alt="麦动 KTV Logo">
</p>

<h1 align="center">麦动 KTV</h1>

<p align="center">面向 Android TV 的本地与在线点歌 KTV 应用</p>

<p align="center">
  <a href="https://github.com/kirktools/maidong-ktv/releases/latest">下载最新版本</a> ·
  <a href="https://github.com/kirktools/maidong-ktv/releases">更新日志</a> ·
  <a href="https://gitee.com/yangyachao-X/maidong-ktv">上游原项目</a> ·
  <a href="README.en.md">English</a>
</p>

> **衍生维护与非商用声明**
>
> 本仓库基于 **杨家三郎（yangyachao-X）** 开源的 [maidong-ktv](https://gitee.com/yangyachao-X/maidong-ktv)（3.0.4）进行个人维护与体验优化。
> 本软件（含源码与 APK）**完全免费开源、严禁任何形式的营利性/商业使用**（包括打包售卖、硬件预装、收费技术支持或商业运营）。完整条款见 [LICENSE](./LICENSE)。

## 本仓库维护改动

- **i歌霸单连接串行下载**：改为严格单歌单连接串行（`TOTAL=1` / `PER_SONG=1`），避免并发连接触发上游 `HTTP 403` 风控，同时完善非 206 响应头与错误体诊断。
- **点歌与下载排队体验**：防重复点击/重复下载；列表与顶栏明确区分「下载中 X%」与「排队中」；未下载歌曲直接进入「已点」列表（暂不可播），轮到它播放时自动保留位置并顺延播放队列中下一首可播歌曲。
- **手机扫码点歌实时进度**：手机端页签随 1.5s 心跳实时更新 `下载中 X% · 速度`、`排队中 #N`、`已暂停`、`下载失败` 与 `本地` 状态，已点页按真实正在播放歌曲标注。
- **测试版隔离（DEV）**：`debug` 构建使用独立包名 `com.local.ktv.qa`、名称 `麦动 DEV` 及带 `DEV` 徽标的图标与电视横幅，可与正式版同机并存。
- **应用内更新源**：应用内检查更新切换至本仓库 [GitHub Releases](https://github.com/kirktools/maidong-ktv/releases)，并按构建变体严格匹配对应 APK。

## 核心功能

### 曲库与点歌

| 来源 | 使用方式 |
| --- | --- |
| **i歌霸** | 内置目录（81,801 曲 / 4,807 歌手 / 63 分类 / 7 榜单）可离线浏览；在线歌曲需登录 i歌霸账号后单连接缓存播放。 |
| **YC** | 首次使用需登录并下载索引，在本地检索、点歌后在线流式解密播放。 |
| **本地 / U 盘 / OpenList** | 本地与 U 盘文件直接播放，OpenList 支持网盘直读；三种来源统一参与检索与点播。 |

- 支持 TV 遥控器完整焦点导航与手机扫码点歌（歌名、歌手、拼音首字母、语种筛选）。
- 支持已点、已唱、常唱、收藏、批量点歌与队列置顶。

### 播放、下载与存储

- 支持小窗/全屏播放、切歌、重唱、进度跳转、原伴唱切换、音画同步与片头字幕；播放引擎可选自动、ExoPlayer 或 FFmpeg。
- 支持后台下载、断点续传、失败重试与自动清理旧缓存；本机默认保存目录为 `/storage/emulated/0/MaidongKTV/video/cloud-song`，U 盘目录为所选卷根目录下的 `maidongktv/video/cloud-song`。
- U 盘/内存卡使用详见 [U 盘与内存卡说明](docs/usb-song-import.md)；网盘配置详见 [OpenList 设置说明](docs/openlist.md)。

## 隐私与联网边界

- 本地运行为主，无第三方统计埋点或广告 SDK。
- 联网仅用于：曲库索引更新、已登录曲库账号鉴权与媒体下载、OpenList 网盘直读/上传、以及启动/手动检查 [GitHub Releases](https://github.com/kirktools/maidong-ktv/releases) 更新。
- 手机点歌服务仅监听局域网本地端口，不经由公网中转。

## 安装与升级提示

- **首次从原上游版本（yangyachao-X）切换至本仓库正式版**：因签名证书不同，Android 系统不允许直接覆盖安装，请**先卸载旧版再安装本仓库正式版 APK**（`/storage/emulated/0/MaidongKTV` 中已下载的歌曲与缓存不受影响，仅需重新登录曲库账号）。
- **本仓库后续版本**：应用启动或在设置中检查更新会自动拉取 [GitHub Releases](https://github.com/kirktools/maidong-ktv/releases) 并支持直接覆盖安装，无需再次卸载。

## 本地开发与构建

需本机安装 JDK 17 与 Android SDK（`compileSdk 35`、`NDK 27.0.12077973`），推荐使用 `Makefile` 统一入口（底层调用标准 `./gradlew`）：

```bash
make help               # 查看全部命令
make check              # 公开内容隐私自检 + JS 语法检查 + 单元测试
make dev TV=<电视IP>     # 构建带 DEV 图标的测试版（com.local.ktv.qa）并自动 ADB 安装
make release-dry-run    # 发版预演（BUMP=patch|minor|major，不改文件不推送）
make release            # 确认后递增版本、打 vX.Y.Z tag 并推送触发 GitHub Release
```

## 上游致谢

衷心感谢原作者及原项目贡献者的开源工作：

- 原作者：**杨家三郎** — [gitee.com/yangyachao-X/maidong-ktv](https://gitee.com/yangyachao-X/maidong-ktv)
- **HaoZi**（[HaoZi11111](https://gitee.com/HaoZi11111)）：YC 曲库索引、账号接入与在线流式播放模块
- **survive_thrive**（[DHJ151250](https://gitee.com/DHJ151250)）：电视存储路径适配、排行榜渲染与手机搜索超时修复
- **GJtest2024**（[GJ20261108](https://gitee.com/GJ20261108)）：全屏进度条遥控器焦点/拖动修复与歌曲来源标识
