# 能查到哪些题

[第二版下载](https://github.com/PeterTianbuhan/oi-problem-index/releases/tag/v2026.12.17.2) · [来源与使用范围](../SOURCES.md) · [查号示例](../README.md#直接使用)

已收录 **103,024 个题目条目**，可以用 **155,280 个来源编号** 查询。比赛、书和文章在原有条目上增加出现记录。同一道题被两场比赛使用、被三篇文章引用，仍算一个条目。

## 六个方向

方向 | 已经能查到什么 | 还缺什么
--- | --- | ---
国内经典题 | [网络流 24 题](../data/refs/network-flow.tsv)有 24 个不同条目。《信息学奥赛一本通·提高篇》的 250 处引用对应 246 个条目，其中 172 个还查得到其他编号体系的题号。 | 部分早年习题只能查到一处。加强版和子任务分列，参见[关系类型](schema.md)。 |
国内赛事 | [联合省选](../browse/联合省选.md) 2020 至 2026 年的 9 份卷子有 54 个题位、48 个条目。[GESP](../browse/GESP.md) 2023 年 3 月至 2026 年 9 月的 108 组有 216 个编程题位。 | [各省选拔赛](../browse/省选.md)中，ZJOI 139 次记录有 83 个题位，HNOI 165 次有 97 个，SDOI 166 次有 109 个。遇到冲突，保留已知的年份和出处。 |
国际主要赛事 | [IOI](../browse/IOI.md) 1989 至 2026 年有 215 个题位。APIO 国际卷有 59 个。[JOISC](../browse/JOISC.md) 2012 至 2026 年含 2026 Final 共 183 个。[ICPC 总决赛](../browse/ICPC-WF.md) 1990 至 2025 年有 365 个题位，5 道题两届共用。 | 早期地区赛、外卷与国内改编版仍有缺口。APIO 中国区与国际卷分开。 |
各国和小众赛事 | [韩国选拔](../browse/KTSC.md) 2019 至 2026 年有 64 个题位，[英国 BIO](../browse/BIO.md) 1997 至 2026 年首轮有 90 个，[HKOI](../browse/HKOI.md) 有 126 个。乌克兰 UOI 决赛有 82 个。 | 部分 BIO 早期题只有卷面编号。HKOI 未列 2020 年卷。澳大利亚 AIO、AIIO、FARIO 记录了 267 次出现，未编题位。 |
跨站同题 | 39,016 个条目有多个编号，含同站内部号。2024、2025 两届 JOISC 的 24 个题位都能从洛谷 P 号、AtCoder 和 oj.uz 找到同一个条目。 | 仍可能有分开的译名或误合并。跨站编号相同和题名相同都不足以认定同题。 |
书籍、文章和历史引用 | 四本书有 1,642 处配套定位。另有 1,321 处 OI Wiki、849 处 CP-Algorithms 引用，可查到具体文件和行。 | 只涵盖列明的公开资料。训练计划、评语和私人题单不随库发布。 |

**怎样理解这些数字**　题位统计的是索引中已确认的位置。例子中的已收录数不能用来推算全球总题数。`id` 的数量还会随着同题订正而下降。题目出现在此索引里，也不保证原站可以提交。

## 外部链接实测

选用八个公开算法库中的 C++ 验证文件。测试只读取显式指向题目的 URL，按原始 URL 去重，用 [第一版](https://github.com/PeterTianbuhan/oi-problem-index/releases/tag/v2026.12.17)和本版各自的 `batch` 命令查询。一条 URL 仅在精确返回一个 ID 时算命中。题名搜索、候选提示、同名推断均不计入。测试不执行上游代码。

样本 | 不同 URL | 首版命中 | 第二版命中
--- | ---: | ---: | ---:
第一组四个算法库 | 625 | 253 | 609
第二组四个算法库 | 596 | 214 | 595
第二组扣除第一组已出现的 URL | 293 | 32 | 292

第一组首次测试命中 601 个。随后补了 AOJ 的课程链接、yukicoder 不同编号方式和测试用题，再测命中 609 个。余下 16 个 AtCoder 链接把显示题位写入了任务代码，`search` 能给出候选，`batch` 保持未命中。第二组在这些调整之后测试，最后一行是未用于修正的新增链接。它与前一行有包含关系，不能相加。

第二组新增 URL 中 205 个来自 yukicoder，55 个来自 Aizu，33 个来自 Library Checker。这项测试衡量给定链接是否可定位，不能衡量同题归并准确率、题目可提交性或全球题目覆盖率。作为额外检查，首版在这些样本中能唯一解析的 URL 在本版没有丢失。

## 离线复测

在仓库根目录运行 `python3 index.py build`。以下各行链接均固定在测试使用的提交。将每个仓库的副本或源码 tar.gz 放在本地即可。无需安装依赖，不要将这些材料提交进索引。

第一组 | 第二组
--- | ---
[ei1333/library](https://github.com/ei1333/library/tree/5b877b0d84925a027fafa142d3550f3b74efc0ea) | [sotanishy/cp-library-cpp](https://github.com/sotanishy/cp-library-cpp/tree/1175ff88cf60d3ef46712d87589c47726eaa3458)
[NyaanNyaan/library](https://github.com/NyaanNyaan/library/tree/b3981adc80a800b2584980b01821324ea6c77183) | [maspypy/library](https://github.com/maspypy/library/tree/0b1b355b503fc4a096004524d4f35b9cee638654)
[suisen-cp/cp-library-cpp](https://github.com/suisen-cp/cp-library-cpp/tree/c49e847ae29ed11510ad9cd7713f5ec77ddf20b1) | [nachiaVivias/cp-library](https://github.com/nachiaVivias/cp-library/tree/82b31d525be25f066781808f0bbacd0ac1eabd5e)
[hitonanode/cplib-cpp](https://github.com/hitonanode/cplib-cpp/tree/30eca5de7eb8e520cd13d5d7fd23d9edaeebe60e) | [tko919/library](https://github.com/tko919/library/tree/718014e53853550de7836a7e9ad0b9cc4adcc5b3)

```sh
python3 tools/coverage.py A1.tar.gz A2.tar.gz A3.tar.gz A4.tar.gz
python3 tools/coverage.py B1.tar.gz B2.tar.gz B3.tar.gz B4.tar.gz
python3 tools/coverage.py --exclude A1.tar.gz --exclude A2.tar.gz \
  --exclude A3.tar.gz --exclude A4.tar.gz B1.tar.gz B2.tar.gz B3.tar.gz B4.tar.gz
```

脚本读取不超过 2 MiB 的 `.test.cpp`、`.test.cc` 和 `.test.hpp` 文件，支持字面量 `#define PROBLEM` 和 `// competitive-verifier: PROBLEM`，跳过标有 `DUMMY` 的占位行。`combined.unique` 是去重、排除后恰好命中一个 ID 的 URL 数。`url_sha256` 按 URL 排序、每条加 LF 后计算。第一组摘要为 `9f6702a311c64b2e024b80e02ab42d245b37343bbc700e5dfb21420de1df5d16`，第二组扣除重复项后为 `833c52fe16e5082a4a9297660632a2baf3c37bff09ca0f95f25b4d1c6c6c6ec0`。

## 已参与补录的资料

本次使用的 CP-Algorithms 练习章节中，排除仅指向整场 Gym 的网址后，833 个不同链接均可定位。用[本地导入方法](local.md)检查的两份资料快照中，USACO Guide 命中 1,472 / 1,476，SFOI 命中 717 / 717。余下四个链接包括两场 Gym、一页比赛目录和一个旧 IP 地址。这些材料参与了缺口排查，单独记录。仓库不含两份本地题单。
