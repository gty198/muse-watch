# Muse Watch

[查看 Meta Muse 开放地区](https://gty198.github.io/muse-watch/) · [查看更新记录](https://github.com/gty198/muse-watch/actions)

收录 Meta 已宣布开放以及多方报道上线的地区，支持按中文名、英文名和地区代码查询。名单反映公开消息，具体账号资格和平台支持以 Muse 为准。

GitHub Actions 按五分钟间隔调度，实际运行可能延迟。检查时间以北京时间显示，页面每分钟重新读取一次数据。只跟踪新增和证据等级提升，来源异常或删项时保留已有记录。

- 官方依据为 [Meta 地区公告](https://www.facebook.com/business/news/more-ways-to-grow-your-small-business-with-muse)、[印度公告](https://about.fb.com/news/2026/12/muse-is-now-available-in-india-the-worlds-first-personal-ai-agent-built-for-everyone/)及 [Meta 新闻室](https://about.fb.com/feed/) 英文标题。
- [MetaAmuse](https://metaamuse.com/rollout-tracker/) 和 [GetMuseHelp](https://getmusehelp.com/muse-not-in-your-country/) 为第三方参考。单一第三方来源的新增地区标记为待核实。以色列的上线另见 [Ctech 报道](https://www.calcalistech.com/ctechnews/article/rjcfqzwb7g)。
- 项目使用 Python 标准库及 curl。运行 `python3 -m unittest` 测试，`python3 build.py --seed` 从初始名单构建预览，`python3 -m http.server 8080 -d _site` 在本机查看。后续构建读取上次发布的快照，保留变更记录。

备用地区名单来自 [MetaMuseAI](https://metamuseai.site/muse/availability/)。[台湾旗帜 SVG](https://commons.wikimedia.org/wiki/File:Flag_of_the_Republic_of_China.svg) 取自 Wikimedia Commons，内嵌显示。

开放时间默认按当地开放日从新到旧排列，可切换为从早到晚或按地理区域显示。首批 51 个地区的日期经 [MetaAmuse 时间线](https://metaamuse.com/rollout-tracker/) 和当地报道核对。新地区在有开放依据及有效日期后自动归入对应日期。缺少日期时单列，不使用监控发现时间代替。
