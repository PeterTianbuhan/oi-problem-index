# OI Problem Index · 信息学竞赛题目索引

用一个题号，查到这道题在哪些地方出现过。也可以选几套比赛和教材，得到一份去重后的题目清单。

[按年份翻比赛](#按年份翻比赛) · [核对自己的题库](docs/targets.md) · [覆盖情况](docs/coverage.md) · [下载数据库](https://github.com/PeterTianbuhan/oi-problem-index/releases/latest) · [数据格式与 SQL](docs/schema.md) · [补一条记录](CONTRIBUTING.md)

## 天天爱跑步

[NOIP 2016 提高组](browse/NOIP.md#2016) 第一天第二题

[洛谷 P1600](https://www.luogu.com.cn/problem/P1600) · [UOJ 261](https://uoj.ac/problem/261) · [LibreOJ 2359](https://loj.ac/p/2359) · [BZOJ 4719](https://github.com/trinitrotofu/BZPRO/blob/3cf8101c051cca93fe436d97a624d48db124f419/index.html#L3760) · CH 6303

在 OI Wiki 的[前缀和与差分](https://github.com/OI-wiki/OI-wiki/blob/f5e9535ed57232cdcc631b4f0a29785527ef0cce/docs/basic/prefix-sum.md#L373)和[线段树合并与分裂](https://github.com/OI-wiki/OI-wiki/blob/f5e9535ed57232cdcc631b4f0a29785527ef0cce/docs/ds/seg-merge-split.md#L119)里都能读到这道题。它还出现在《算法竞赛进阶指南》0x63 和《深入浅出程序设计竞赛》[树这一章的第 18 题](https://www.luogu.com.cn/training/207)。

这道题的长期编号是 `OPI-00071709`。上面五个编号都能查到它。

## 按年份翻比赛

- 国内赛事　[NOI](browse/NOI.md) · [NOIP](browse/NOIP.md) · [CSP-J/S](browse/CSP.md) · [联合省选](browse/联合省选.md) · [各省选拔赛](browse/省选.md) · [GESP](browse/GESP.md) · [HKOI](browse/HKOI.md)
- 国际赛事　[IOI](browse/IOI.md) · [APIO](browse/APIO.md) · [ICPC 总决赛](browse/ICPC-WF.md) · [Baltic OI](browse/BOI.md) · [CEOI](browse/CEOI.md) · [EGOI](browse/EGOI.md) · [eJOI](browse/eJOI.md)
- 各国赛事　[USACO](browse/USACO.md) · [JOI](browse/JOI.md) · [JOISC](browse/JOISC.md) · [JOIG](browse/JOIG.md) · [韩国选拔赛](browse/KTSC.md) · [英国 BIO](browse/BIO.md) · [加拿大 CCC](browse/CCC.md) · [加拿大 CCO](browse/CCO.md) · [新加坡 NOI](browse/NOISG.md) · [克罗地亚 COCI](browse/COCI.md)

[2020 年联合省选](browse/联合省选.md#2020)的《冰火战士》是 A 卷第一天第一题，也是 B 卷第一天第三题。查任一位置都会得到同一条记录。另一个例子是 ICPC 总决赛的《斯芬克斯的谜语》，它同时出现在 [2022 年 W 题](browse/ICPC-WF.md#2022)和 [2023 年 A 题](browse/ICPC-WF.md#2023)。

## 用比赛和教材选题

[安徽和湖南 2017 年的两份省选卷](browse/省选.md#2017)各有六题。它们共用同一组六题，《队长快跑》在两份卷上都位于第二天第二题。合并两卷后，这道题只占清单的一行，仍能从这行找到两份出处。

[本版选了 31 个赛事系列和 8 份训练资料](docs/coverage.md)。共 11,764 处题位和引用，归入 **11,129 个题目条目**。其中 370 道出现在两个或更多选定来源中。[下载这份清单](https://github.com/PeterTianbuhan/oi-problem-index/releases/latest/download/targets.jsonl.gz)或[选出自己需要的部分](docs/targets.md)。

## 全库收了多少

[第三版](https://github.com/PeterTianbuhan/oi-problem-index/releases/tag/v2026.12.17.3)收录 **101,616 个题目条目**，对应 **155,658 个来源编号**。其中 39,766 个条目有多个编号，包括同一题站的历史号和内部号。全库也包含尚未纳入选题范围的题目。

- [比赛记录](data/contests)包含 6,588 个场次或组别。38,261 次题目出现中，有 36,527 次能定位到题位。
- [文献和训练引用](data/refs)包含 1,321 处 OI Wiki 引用、849 处 CP-Algorithms 引用和四本书的公开配套索引。AtCoder Daily Training 的 31,444 次选题单独记录。
- [来源编号](data/sites)涉及 84 种编号体系，含题站、档案和书中编号。题面和测试数据留在原站。

[覆盖情况与已知空白](docs/coverage.md)列出了具体年份、尚待核对的对应和外部链接复测结果。

## 直接使用

[SQLite 下载](https://github.com/PeterTianbuhan/oi-problem-index/releases/latest/download/oi.sqlite.gz) · [JSON Lines 下载](https://github.com/PeterTianbuhan/oi-problem-index/releases/latest/download/oi.jsonl.gz) · [校验和](https://github.com/PeterTianbuhan/oi-problem-index/releases/latest/download/SHA256SUMS)

解压即可查询。SQLite 适合本地查号、筛选和关联，JSON Lines 每行一道题，适合批量导入。也可以从仓库的 TSV 离线构建。需要 Python 3.9 或更新版本，仅用标准库。

```sh
git clone https://github.com/PeterTianbuhan/oi-problem-index.git
cd oi-problem-index
python3 index.py build

python3 index.py show 'UOJ 261'
python3 index.py show 'OPI-00071709'
python3 index.py compare 'AHOI 2017 D2 T2' 'HNOI 2017 D2 T2'
python3 tools/targets.py --edition 'HNOI 2017' --edition 'AHOI 2017'
python3 index.py show 'NOIP 2016 提高组 D1 T2'
python3 index.py search '天天爱跑步'
python3 index.py contest 'IOI 2008'
python3 index.py show 'JOISC 2025 D1 T1'
python3 index.py show 'ICPC 2023 WF A'
python3 index.py show 'GCJ 2019 1C C'
python3 index.py --json show 'ABC042 C'
```

批量查号时每行一个输入。站点可能使用相同的编号，建议写成 `洛谷 P1600` 或 `luogu:P1600`。不确定的输入会返回 `unknown` 或 `ambiguous`。用 `dedup` 合并同题时，程序会保留输入行，并单列无法确认的编号。

```sh
printf '%s\n' '洛谷 P1600' 'CF4A' 'https://uoj.ac/problem/261' | python3 index.py batch
printf '%s\n' 'LOJ 2022' 'HNOI 2017 D2 T2' 'P1600' | python3 index.py dedup
```

[完整字段和查询示例](docs/schema.md) · [可选本地引用](docs/local.md) · [数据来源与许可](SOURCES.md)

## 共同维护

欢迎补充比赛、翻译名、其他题站的编号，或指出两条记录不该合并。最简单的方式是[贴出题号和一个公开出处](https://github.com/PeterTianbuhan/oi-problem-index/issues)。也可以按[贡献说明](CONTRIBUTING.md)直接修改 TSV。

代码与文档采用 MIT。编者对独立整理的事实索引所享有的权利按 CC0 开放。合订版另含 OI Wiki 和 CP-Algorithms 贡献者的两张 CC BY-SA 4.0 引用表。[发布页](https://github.com/PeterTianbuhan/oi-problem-index/releases/latest)也提供省去这两张表的 `oi-core` 版本。第三方作品保留各自权利，详见[来源与许可](SOURCES.md)。

---

**OI Problem Index** is an open, offline index of programming contest problems. Resolve judge IDs, contest positions and references across languages. [Download SQLite or JSONL](https://github.com/PeterTianbuhan/oi-problem-index/releases/latest) or build locally with `python3 index.py build`. No problem statements or test cases are distributed.
