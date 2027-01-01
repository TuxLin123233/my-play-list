# LinSifan 喜欢的音乐

> 437 首循环播放的私藏，按风格收好。

![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-online-816d70?style=flat-square)
![Songs](https://img.shields.io/badge/songs-437-1c1c1c?style=flat-square)
![Genres](https://img.shields.io/badge/genres-8-1c1c1c?style=flat-square)
![Vanilla JS](https://img.shields.io/badge/vanilla-JS-1c1c1c?style=flat-square)

**在线访问：<https://tuxlin123233.github.io/my-play-list/>**

> 一本编辑杂志风的私人唱片档案 · 437 首 · 8 个栏目。暖米纸、衬线标题、发丝线，没有渐变和阴影。

<p align="center">
  <img src="docs/preview-cover.jpg" alt="封面故事桌面预览" width="100%">
</p>

## 关于

这是把个人歌单做成的一本静态「私人唱片档案」：有报头、有封面故事、有目录、有曲目页和封底。原始歌单 443 条收藏，按「歌名 + 艺术家」去重后得到 437 首歌；按风格重新分类，并为每首歌准备了专辑封面、时长和音乐平台入口。

界面走编辑杂志风：暖米纸 `#f9f8f6` 打底，只剩一个墨黑 `#1c1c1c` 与一层石墨灰；层次靠留白、字距和 1px 发丝线建立，不用圆角、阴影与渐变。全站唯一的暖色是陈玫 `#816d70`，只出现在选中态与引号上。

整个网站没有后端，也不依赖前端框架，所有数据在构建时生成，直接部署在 GitHub Pages。

## 功能

- 437 首歌，8 种风格栏目
- 报头：卷号、期号、吸顶导航与 1px 阅读进度线
- 封面故事：随机取一首歌做「本期封面」，点「换一首」翻页换片
- 目录：带点线导引的栏目页，点任意一行跳到该栏；悬停反色
- 搜索歌名、艺术家、专辑；按歌名 / 艺术家 / 专辑 / 时长排序
- 网格 / 列表两种视图；列表行悬停整行反色
- 随机一首，打开歌曲详情
- 歌曲详情：编号、专辑、语言、时长、平台入口、分享链接
- 单曲分享链接（`?song=042`）、原生分享 / 一键复制链接
- 听音设备：EDIFIER AtomBuds Plus 与 W820NB 三金标版
- 内页：这份档案是怎么做的（收歌 / 分栏 / 入档）
- 动效：首屏入场、翻页换片、滚动淡入、下划线展开，尊重系统减少动态偏好
- 「其它网站」入口：重力 2048、一事一练、像素小镇、像素画网站、零食柜与 GitHub
- 1200×630 OG 分享卡片，发社交平台时有封面
- 手机端适配，封面懒加载

## 界面预览

<p align="center">
  <img src="docs/preview-contents.jpg" alt="目录页" width="100%">
</p>

<p align="center">
  <img src="docs/preview-collection.jpg" alt="曲目网格视图" width="72%">
  <img src="docs/preview-mobile.jpg" alt="手机端封面" width="22%">
</p>

<p align="center">
  <img src="docs/preview-list.jpg" alt="列表视图" width="72%">
</p>

<p align="center">
  <img src="docs/preview-dialog.jpg" alt="歌曲详情弹窗" width="72%">
</p>

<p align="center">
  <img src="assets/og-cover.jpg" alt="分享卡片" width="100%">
</p>

## 风格分布

| 风格 | 数量 |
| --- | ---: |
| 流行 | 226 |
| 电子 / 舞曲 | 102 |
| 摇滚 / 另类 | 52 |
| 嘻哈 / R&B | 28 |
| 原声 / ACG | 21 |
| 民谣 / 唱作 | 3 |
| 纯音乐 | 4 |
| 爵士 / 蓝调 | 1 |

## 其它网站

- [重力 2048](https://tuxlin123233.github.io/)：一个受重力影响的 2048 小游戏
- [一事一练](https://tuxlin123233.github.io/json-prompt-form/)：AI 长期陪练与存档
- [像素小镇](https://light-field.pages.dev)：云端像素画板：画画、存档、串门，还能投到灯板
- [像素画网站](https://pixel-space-9bn.pages.dev/)：我的像素画作品
- [零食柜](https://tuxlin123233.github.io/my-food-list/)：只收有包装的零食，手账风收藏
- [GitHub](https://github.com/TuxLin123233)：其它开源项目

## 技术栈

- 原生 HTML / CSS / JavaScript，无框架、无构建步骤
- 封面：酷我音乐与 QQ 音乐，下载后统一转为 320×320 WebP
- 风格 / 语言：QQ 音乐（网易云音乐兜底）
- 部署：GitHub Pages

## 项目结构

```text
.
├── index.html
├── favicon.svg
├── css/
│   └── style.css
├── js/
│   ├── app.js
│   └── data.js
├── covers/                 # 437 张本地封面
├── assets/
│   └── og-cover.jpg        # 1200×630 分享卡片
├── data/
│   ├── playlist.csv        # 原始歌单
│   ├── songs_raw.json      # QQ 音乐抓取结果
│   ├── kuwo_songs.json     # 酷我封面 / 时长
│   └── songs.json          # 合并后的最终数据
├── docs/                   # README 预览图
└── tools/
    ├── fetch_metadata.py
    ├── build_site_data.py
    └── 更新歌单.py           # 一步到位更新并发布
```

## 本地运行

```bash
python3 -m http.server 8000
# 打开 http://localhost:8000/
```

直接双击 `index.html` 也能打开，但建议用本地服务器。

## 更新歌单

一条命令搞定：抓元数据 → 下载封面 → 同步页面数字 → 提交并推送。

```bash
python3 tools/更新歌单.py                        # 用 data/playlist.csv 更新
python3 tools/更新歌单.py ~/Downloads/新歌单.csv   # 直接换用新导出的 CSV
```

可用参数：`--no-push`（只提交不推送）、`--no-commit`（只更新文件）、`--no-covers`（不下载缺失封面）、`-m "..."`（自定义提交说明）。

也可以分步执行：

1. 把新的歌单导出为 CSV，替换 `data/playlist.csv`。列名需要是：`歌曲名,艺术家,专辑名`。
2. 抓取风格与平台信息：

   ```bash
   python3 tools/fetch_metadata.py
   ```

3. 合并数据并下载封面：

   ```bash
   python3 tools/build_site_data.py --download-covers
   ```

4. 提交并推送：

   ```bash
   git add .
   git commit -m "更新歌单"
   git push
   ```

## 说明

- 歌单、封面和音乐元数据版权归原作者及平台所有，本项目仅作个人展示。
- 代码以 MIT License 开源。

---

Made by [TuxLin123233](https://github.com/TuxLin123233)
