# 来源和使用范围

OI Problem Index · 2026-12

本项目记录题号、题名、公开链接、比赛位置和文献定位。题面、题解、评测数据、书籍正文、难度意见和用户记录均不在分发范围。部分链接指向存档、目录或已停用的站点。链接只说明出处，不保证该站当前可以提交。

## 使用和署名

- [MIT](LICENSE) 适用于本仓库编写的程序与文档。
- 编者对独立整理的事实索引及其编排拥有的权利按 [CC0 1.0](LICENSES/CC0-1.0.txt) 开放。上游保留各自的权利，项目不为第三方作品重新授权。原题或测试数据的使用请另行向权利人确认。
- [OI Wiki 引用表](data/refs/oi-wiki.tsv) 单独按 [CC BY-SA 4.0](LICENSES/CC-BY-SA-4.0.txt) 提供。原作者为 [OI Wiki 贡献者](https://github.com/OI-wiki/OI-wiki/graphs/contributors)，来源为 [OI Wiki](https://oi-wiki.org/) 的[固定版本](https://github.com/OI-wiki/OI-wiki/tree/f5e9535ed57232cdcc631b4f0a29785527ef0cce)。本项目将章节名、文内链接和行号整理为结构化引用，统一了题号。逐条原文链接在 `source` 列。再次分发这张表或其改编时请保留署名、出处、改动说明和许可。
- `oi.sqlite.gz` 与 `oi.jsonl.gz` 是合订版，包含上述独立的 OI Wiki 引用。`oi-core.sqlite.gz` 与 `oi-core.jsonl.gz` 省去这张表，题目 ID 和比赛关系保持一致。发布包随附本说明及两份数据许可。建议下游同时记录所用版本。
- [USACO Guide](https://github.com/cpinitiative/usaco-guide) 和 [SFOI](https://github.com/SFOI-Team/luogu-problem-list) 可用来发现公开题号。本仓库不分发这两份材料的章节选择、推荐顺序、难度或评语。需要它们与各题的关系时，按[本地导入说明](docs/local.md)处理自己取得的副本。

## 题目从哪里来

手工订正、原题目录、比赛档案、各站公开题目列表和文献链接共同构成索引。下面给出入口，每项具体记录附有可复查的链接。除专门标出的固定版本外，在线列表会继续变化。

| 来源 | 使用的公开信息 |
| --- | --- |
| [IOI Statistics](https://stats.ioinformatics.org/tasks/) | 年份、比赛日、序号、英文名和题目代码。按官方题序排列。 |
| [CCF NOI](https://www.noi.cn/zxzy/lnzl/jszl/) 和 [winterant/oi 历史档案](https://github.com/winterant/oi/tree/7afe57662699201d111724eafb1d1e1c2a358252) | NOI、NOIP、CSP 各卷题目。题名不明时用带「编目名」的短标题。每道题保留实际使用的档案或题目页。 |
| [USACO 历届比赛](https://usaco.org/index.php?page=contests) | 场次、组别和题位。题号采用 `cpid`，同一场的金银组分别核对。 |
| [波兰 OI](https://www.oi.edu.pl/l/oi_zadania/) | 官方档案中的届次与短代码。跨年赛季按结束年份记，代码保留为原题符号。 |
| [oj.uz](https://oj.uz/problems) 和 [比赛目录](https://oj.uz/problems/source) | 公开题目、来源页的组别、天次和题位。预赛和决赛分开，排除明确标为练习的条目。 |
| [DMOJ](https://dmoj.ca/api/v2/problems) | 题号、英文题名和可辨认的比赛位置。明确对应的原卷题序优先。 |
| [洛谷](https://www.luogu.com.cn/problem/list)、[LibreOJ](https://loj.ac/problems)、[UOJ](https://uoj.ac/problems) | 公开展示题号、标题、来源标注。洛谷 CF、AT、UVA、SP 题库分别对应上游公开编号、任务代码或标题中明确标注的代码。 |
| [trinitrotofu/BZPRO](https://github.com/trinitrotofu/BZPRO/blob/3cf8101c051cca93fe436d97a624d48db124f419/index.html) | 历史 BZOJ 索引的题号和题名，链接定位到索引行。 |
| [Codeforces](https://codeforces.com/apiHelp) | [赛程](https://codeforces.com/api/contest.list)中已经结束的比赛与[题库](https://codeforces.com/api/problemset.problems)的关联、题名和原站标签。少量旧题号另由公开题目链接补足。未推算 API 省略的分组题位。 |
| [AtCoder](https://atcoder.jp/contests/) 与 [AtCoder Problems](https://github.com/kenkoooo/AtCoderProblems/blob/master/doc/api.md) | [任务](https://kenkoooo.com/atcoder/resources/problems.json)和[比赛对应表](https://kenkoooo.com/atcoder/resources/contest-problem.json)。同一任务允许出现多次。Daily Training 归入引用。 |
| [UVa Online Judge](https://onlinejudge.org/index.php?option=com_onlinejudge&Itemid=8) | 公开卷册中的题号和链接内部编号、[ICPC 总决赛目录](https://onlinejudge.org/index.php?option=com_onlinejudge&Itemid=8&category=45)。目录未给出字母题号时不推算。 |
| [SPOJ](https://www.spoj.com/problems/classical/)、[Timus](https://acm.timus.ru/problemset.aspx?space=1&page=all) | 题目代码或展示编号。SPOJ 以已知明确引用为主，未覆盖全站。 |
| [CSES](https://cses.fi/problemset/) 和 [Library Checker](https://judge.yosupo.jp/) | 题库中的题号、题名和已有分类。[Library Checker 目录](https://github.com/yosupo06/library-checker-problems) |
| 其他题站 | 以 `data/sites` 各表的原题链接为准，部分仅有少量被提及的题目。 |

## 题目在哪里出现过

| 文献或资料 | 定位方式 |
| --- | --- |
| [OI Wiki](https://github.com/OI-wiki/OI-wiki/tree/f5e9535ed57232cdcc631b4f0a29785527ef0cce/docs) | 对应版本中可识别的题目链接，精确到 Markdown 文件和行号。范围包括基础、语言、数学、搜索、动态规划、数据结构、图论、字符串、几何、杂项与专题。 |
| 《深入浅出程序设计竞赛》 | [洛谷公开配套训练](https://www.luogu.com.cn/training/100)中的章节和位置，指向实际训练页。 |
| 李煜东《算法竞赛进阶指南》 | [作者公开的目录和题目列表](https://github.com/lydrainbowcat/tedukuri/tree/b0471bb0bcf6216a45b818d6be2288e23a02347c)，第六次修订。页码指附录印刷页，链接中的 `page` 指摘录 PDF 页。 |
| 《信息学奥赛一本通·提高篇》 | [LibreOJ](https://loj.ac/p/10000) 公开题名标注的章节和例题或练习编号。 |
| 刘汝佳《算法竞赛入门经典（第 2 版）》 | [UVa 配套目录](https://onlinejudge.org/index.php?option=com_onlinejudge&Itemid=8&category=827)中的章节、例题或习题。 |
| 训练和系列 | AtCoder Daily Training、CSES、Library Checker、Ynoi 等属于引用记录。Ynoi 的数字沿用原题标签，不把它推断成历史比赛年份。 |

## 已知边界

- 站点目录、历史题号和题目实体是三个不同的统计对象。本站记录的是已知关联，仍可能留有分开的译名或遗漏的收录点。
- OJ 标题中的年份仅能说明归属时，题号栏留 `-`。有些组别可共用一题。部分早年比赛只存有目录。
- 比赛数据中有原卷，也有按公开归档重建的记录。在引用历史题序时请保留对应的 `source`。NOIP 1996 提高组的两道题在档案中都标为第四题，这两条只记组别。
- 部分链接为书目定位，可能多题共用一个 URL。链接失效、题名有异或需要移除材料时，可以用[贡献说明](CONTRIBUTING.md)中的最简格式报告。
