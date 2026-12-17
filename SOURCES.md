# 来源和使用范围

OI Problem Index · 2026-12 · v2026.12.17.3

本项目记录题号、题名、公开链接、比赛位置和文献定位。题面、题解、评测数据、书籍正文、难度意见和用户记录均不在分发范围。部分链接指向存档、目录或已停用的站点。链接只说明出处，不保证该站当前可以提交。

## 使用和署名

- [MIT](LICENSE) 适用于本仓库编写的程序与文档。
- 编者对独立整理的事实索引及其编排拥有的权利按 [CC0 1.0](LICENSES/CC0-1.0.txt) 开放。上游保留各自的权利，项目不为第三方作品重新授权。原题或测试数据的使用请另行向权利人确认。
- [OI Wiki 引用表](data/refs/oi-wiki.tsv) 单独按 [CC BY-SA 4.0](LICENSES/CC-BY-SA-4.0.txt) 提供。原作者为 [OI Wiki 贡献者](https://github.com/OI-wiki/OI-wiki/graphs/contributors)，来源为 [OI Wiki](https://oi-wiki.org/) 的[固定版本](https://github.com/OI-wiki/OI-wiki/tree/f5e9535ed57232cdcc631b4f0a29785527ef0cce)。本项目将章节名、文内链接和行号整理为结构化引用，统一了题号。逐条原文链接在 `source` 列。再次分发这张表或其改编时请保留署名、出处、改动说明和许可。
- [CP-Algorithms 引用表](data/refs/cp-algorithms.tsv) 单独按 [CC BY-SA 4.0](LICENSES/CC-BY-SA-4.0.txt) 提供。原作者为 [CP-Algorithms 贡献者](https://github.com/cp-algorithms/cp-algorithms/graphs/contributors)，来源为 [CP-Algorithms](https://cp-algorithms.com/) 的[固定版本](https://github.com/cp-algorithms/cp-algorithms/tree/8aa4f0091d8289f5de08ba13668c1873be2694f8)。本项目从练习章节提取篇章路径、行号和题目链接，规范为可关联的题号。`source` 列指向实际文件和行号。再分发这张表或其改编时请保留署名、出处、改动说明和许可。
- `oi.sqlite.gz` 与 `oi.jsonl.gz` 是合订版，包含上述两张独立的引用表。`oi-core.sqlite.gz` 与 `oi-core.jsonl.gz` 省去这两张表，题目 ID 和比赛关系保持一致。`identifiers.tsv.gz` 与 `targets.jsonl.gz` 也不含这两张表的引用。发布包随附本说明及两份数据许可。建议下游同时记录所用版本。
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
| [Codeforces](https://codeforces.com/apiHelp) | [赛程](https://codeforces.com/api/contest.list)中已经结束的比赛与[题库](https://codeforces.com/api/problemset.problems)的关联、题名和原站标签。少量旧题号另由公开题目链接补足。对部分分组缺项另查对应轮次的官方题目列表。相同场次的不同组别保留各自题位，核对场次、题名与来源后关联同题。 |
| [AtCoder](https://atcoder.jp/contests/) 与 [AtCoder Problems](https://github.com/kenkoooo/AtCoderProblems/blob/master/doc/api.md) | [任务](https://kenkoooo.com/atcoder/resources/problems.json)和[比赛对应表](https://kenkoooo.com/atcoder/resources/contest-problem.json)。同一任务允许出现多次。Daily Training 归入引用。 |
| [UVa Online Judge](https://onlinejudge.org/index.php?option=com_onlinejudge&Itemid=8) | 公开卷册中的题号和链接内部编号、[ICPC 总决赛目录](https://onlinejudge.org/index.php?option=com_onlinejudge&Itemid=8&category=45)。总决赛题序另对照原卷和历年档案。 |
| [SPOJ](https://www.spoj.com/problems/classical/)、[Timus](https://acm.timus.ru/problemset.aspx?space=1&page=all) | 题目代码或展示编号。SPOJ 以已知明确引用为主，未覆盖全站。 |
| [CSES](https://cses.fi/problemset/) 和 [Library Checker](https://judge.yosupo.jp/) | 题库中的题号、题名和已有分类。[Library Checker 目录](https://github.com/yosupo06/library-checker-problems) |
| [温中 OI 各省历届省选题](https://wzoi.cn/s/28) 与 [A-learner 各省省选](https://www.a-learner.com/blog/oi/provincial_oi) | 对照历史年份、轮次、天次和题名。部分原卷只有回忆或选手记录，保留对应出处。遇到顺序冲突先留空。 |
| [CCF GESP](https://gesp.ccf.org.cn/101/1010/index.html) | 以 C++ 试卷编程部分为准，按试题名和原卷题位对应洛谷。2023 年 3 月二级另查[公开历届题目](https://www.xdzoi.com/sol/gesp/level2/2023-03/)。 |
| [THUSAAC](https://github.com/THUSAAC) | 2022 年决赛、2023 年初赛和决赛的字母与题名取自相应年份的公开题目配置，逐条附固定版本链接。题面和评测材料依主办方使用协议另行获取。 |
| [加拿大 CEMC](https://cemc.uwaterloo.ca/resources/past-contests)、[WCIPeg](https://wcipeg.com/) | 核对 CCC 初级、高级和 CCO 的题名与题序。初高级组共用题保留两处记录，数据范围不一致时区分版本。 |
| [新加坡 NOI 档案](https://github.com/noisg/sg_noi_archive) | 2018 至 2026 年决赛。`noisg:` 定位到各年公开 PDF 上的题号，链接固定到对应的仓库提交。 |
| [欧洲青少年信息学奥赛历届任务](https://ejoi.eu/Problems) | `ejoi:` 记录年份、天次、题序及公开原题文件。2018 年按原卷字母排序。[译题编号](data/refs/junior-letters.tsv)与[网页次序差异](data/refs/junior-directory.tsv)另存。 |
| [省选目录](https://www.a-learner.com/blog/oi/provincial_oi)、[温州中学 OJ](https://wzoi.cn/s/28)、[QOJ](https://qoj.ac/) | 对照公开卷面、历届分组、地区和共用赛题。档案中的题号可作定位，不按编号相邻推断题序。 |
| [日本信息奥赛委员会](https://www2.ioi-jp.org/problem_archive.php) | JOI 本选、公开赛、春季合宿及女性部门的原题页。2026 年的 Final 保留正式名称，另可用 JOISC 2026 检索。 |
| [韩国 IOI 选拔](https://www.ioikorea.kr/archives/ioitst/) 与 [BIKO](https://www.biko.kr/) | 2019 至 2026 年的原站代码、轮次、题位、韩文题名及评测页。 |
| [Szkopuł 的波兰 OI 档案](https://szkopul.edu.pl/task_archive/oi/)、[PA 档案](https://szkopul.edu.pl/task_archive/pa/)、[SIO2](https://sio2.mimuw.edu.pl/) 和 [CSES POI](https://cses.fi/poi/list/) | 官方分组、短代码、收录点、波兰语及英语标题。PA 试机题另列为引用。 |
| [HKOI](https://hkoi.org/en/past-problems/)、[BIO](https://www.olympiad.org.uk/problems.html)、[IARCS](https://www.iarcs.org.in/inoi/archives.php)、[ORAC](https://orac2.info/hub/competitions/) | 公开卷面、组别和档案中的任务。早年试卷缺少独立标题时用标明「编目名」的定位名。澳大利亚部分场次暂只记归属。 |
| [COCI](https://hsin.hr/coci/)、[乌克兰 UOI](https://uoi.eolymp.space/)、[Open Olympiad](https://inf-open.ru/)、[CEOI](https://ceoi2025.utcluj.ro/)、[eJOI](https://ejoi2024.gov.md/tasks/) 等 | 原题、比赛日和题位。LibreOJ 的译题来源说明辅助对应。CEOI 2025 按[正式计分表](https://ceoi2025.utcluj.ro/uploads/docs/1752234865_clasament.pdf)区分两天，eJOI 2024 按主办方任务列表排列。 |
| [ICPC 总决赛题面存档](https://archive.algo.is/icpc/)、[1996 目录](https://icpcarchive.github.io/ICPC-World-Finals/1996-ICPC-World-Finals/problems/index.html)、[ICPC](https://worldfinals.icpc.global/problems/)、[ICPC Kattis](https://icpc.kattis.com/problem-sources) | 1990 至 2025 各卷题名与字母。另参照 [ICPC Contest Archive](https://github.com/icpc-contest-archive/contests/tree/e519ada5755d6908965c728d54654edc0b5909bd/problemsets) 核对各站已有编号的比赛归属及同题关系，`basis` 中的赛站代码可在该目录查询。 |
| [Google Coding Competitions](https://github.com/google/coding-competitions-archive/tree/87385db7dbd81b281225412b8ad496334536d016) 与 [Zibada 历史档案](https://zibada.guru/gcj/) | 以固定版本内的任务名称与来源为准，核对归属赛事、轮次与字母。练习重用原题时保留练习出处。 |
| [POJ](http://poj.org/problemlist?volume=1)、[TIOJ](https://tioj.ck.tp.edu.tw/problems)、[CodeChef](https://www.codechef.com/practice)、[SGU](https://codeforces.com/problemsets/acmsguru)、[LightOJ](https://lightoj.com/problems/category)、[Kattis](https://open.kattis.com/problems) | 公开题目列表中的编号、名称与可定位的公开网址。部分早期题站已停止维护。 |
| [Aizu](https://onlinejudge.u-aizu.ac.jp/)、[yukicoder 题库](https://yukicoder.me/api/v1/problems) 和 [赛事列表](https://yukicoder.me/api/v1/contest/past) | Aizu 题号与课程。yukicoder 的 No 与 ProblemId 分列，题位为同一场的 ProblemIdList 和 Problems 两个有序列表给出的一基序号。抽查了 47 场题目页的字母次序。 |
| [Timus 赛事档案](https://acm.timus.ru/archive.aspx?space=1) | 比赛专属编号、字母与标题。关联普通题号还须题名唯一，且来源栏或同一场其他题目的来源相互印证。 |
| 其他题站 | 以 `data/sites` 各表的原题链接为准，部分仅有少量被提及的题目。 |

## 题目在哪里出现过

| 文献或资料 | 定位方式 |
| --- | --- |
| [OI Wiki](https://github.com/OI-wiki/OI-wiki/tree/f5e9535ed57232cdcc631b4f0a29785527ef0cce/docs) | 对应版本中可识别的题目链接，精确到 Markdown 文件和行号。范围包括基础、语言、数学、搜索、动态规划、数据结构、图论、字符串、几何、杂项与专题。 |
| [CP-Algorithms](https://cp-algorithms.com/) | Practice Problems / Practise Problems 各节。定位到固定版本的 Markdown 行号。只给出比赛网址时，须另有明确题号才能归入具体题目。 |
| 网络流 24 题 | [LibreOJ 系列](https://loj.ac/p/6000)及[洛谷](https://www.luogu.com.cn/training/100916)。题目是否有可用数据以原站说明为准。 |
| 《深入浅出程序设计竞赛》 | [洛谷公开配套训练](https://www.luogu.com.cn/training/100)中的章节和位置，指向实际训练页。 |
| 李煜东《算法竞赛进阶指南》 | [作者公开的目录和题目列表](https://github.com/lydrainbowcat/tedukuri/tree/b0471bb0bcf6216a45b818d6be2288e23a02347c)，第六次修订。页码指附录印刷页，链接中的 `page` 指摘录 PDF 页。 |
| 《信息学奥赛一本通·提高篇》 | [LibreOJ](https://loj.ac/p/10000) 公开题名标注的章节和例题或练习编号，部分另有[配套题站](http://ybt.ssoier.cn/)编号。 |
| 刘汝佳《算法竞赛入门经典（第 2 版）》 | [UVa 配套目录](https://onlinejudge.org/index.php?option=com_onlinejudge&Itemid=8&category=827)中的章节、例题或习题。 |
| 训练和系列 | AtCoder Daily Training、CSES、Library Checker、Ynoi 等属于引用记录。Ynoi 的数字沿用原题标签，不把它推断成历史比赛年份。 |

## 已知边界

- 洛谷历史编号 [P4680](https://www.luogu.com/article/aeq8s1ma) 与 [P6558](https://m-sea-blog.com/archives/lg6558) 按存档中明确记载的赛事和题目关联。旧号链接指向历史记录。
- 站点目录、历史题号和题目实体是三个不同的统计对象。本站记录的是已知关联，仍可能留有分开的译名或遗漏的收录点。
- OJ 标题中的年份仅能说明归属时，题号栏留 `-`。有些组别可共用一题。部分早年比赛只存有目录。
- 比赛数据中有原卷，也有按公开归档重建的记录。在引用历史题序时请保留对应的 `source`。NOIP 1996 提高组的两道题在档案中都标为第四题，第三题《挖地雷》和第四题《砝码称重》依据补充目录重建题序。
- 部分链接为书目定位，可能多题共用一个 URL。链接失效、题名有异或需要移除材料时，可以用[贡献说明](CONTRIBUTING.md)中的最简格式报告。
