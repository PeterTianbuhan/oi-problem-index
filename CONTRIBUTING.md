# 一次补一个事实

发现漏题、错配或链接失效时，直接发 [Issue](https://github.com/PeterTianbuhan/oi-problem-index/issues) 就可以。写出题号、应该怎样改，附上能确认这件事的公开链接。涉及同名题时加上年份和组别。

## 可以只改一行

表格使用 UTF-8、制表符分列、LF 换行。第一行保留表头。双引号按 CSV 规则转义。以下是已经收录的示例。

```tsv
handle	title	url
uoj:261	【NOIP2016】天天爱跑步	https://uoj.ac/problem/261
```

```tsv
handle	same_as	basis
uoj:261	luogu:P1600	NOIP 2016 提高组 D1 T2 · 天天爱跑步
```

- **补题号** 在 `data/sites/站名.tsv` 添加题号、公开标题和出处。标题以 `=`、`+`、`-`、`@` 或英文单引号开头时，先加一个英文单引号。前缀统一使用小写，原始编号保留大小写。
- **认同题** 在 `data/same` 将新编号指向已有编号，写明可复查的共同出处。优先使用官方任务代码、明确的跨站题号、同一比赛的题位或经核对的异译名。只有题名相同，先分开。请在 PR 中附上判断所用的链接。
- **补比赛** 在 `data/contests` 记录场次、天次、题位、题号、出处。`D1` 为第一天，数字或字母沿用原题位。单日或天次不明填 `-`，题位不明也填 `-`。不要按相邻题号推断顺序。
- **补引用** 在 `data/refs` 添加作品、章节、位置、题号与公开定位链接。请确认允许再分发。新增作品在 [SOURCES.md](SOURCES.md) 说明来源与许可。
- **补版本** 加强、简化、拆题、不同交互方式等单独建号，在 `data/variants` 写出与原题的关系。修复误合并时移除错误对应并补回归用例。

不收录私有题目、题面、题解、评测文件、用户数据或带有授权参数的链接。提交代码和数据时同意按 [SOURCES.md](SOURCES.md) 中对应条款提供。

## 修改已有归属

保留最初的 [assignments.tsv](data/identity/assignments.tsv) 和已发布的变更记录。先调整题号及同题对应，再运行 `python3 tools/maintain.py plan`，查看哪些编号需要加入、合并或拆分。表中所有编号必须能按顺序重放出与 `data/same` 一致的分组。

在 [changes.tsv](data/identity/changes.tsv) 末尾添加记录。新建题目用 `issue`，给已有题目补充新题号用 `attach`。合并时用 `merge` 给出两边各一个现存题号。误合并时用 `split` 为所有分支分配新号，同一序号下原来的每一个题号恰好列一次。参见[数据格式](docs/schema.md)和第 944 项变更。

确认不同的题放在 [separate.tsv](data/identity/separate.tsv) 中，证据不足、需保留疑点时用 `hold`。已经确认是加强版或改编版的，用版本关系描述差别。若涉及[选定来源](data/scope/sources.tsv)，同时更新对应位置和范围，检查来源中的其他题位有没有错位。

## 验证

```sh
python3 index.py build
python3 tools/duplicates.py --check
python3 -m unittest discover -s tests
python3 tools/browse.py
git diff --check
```

`browse/` 由数据库生成。改变相应比赛或题号时一并更新。修订比赛中的错题号后，请同时查旧号和新号，确认其他场次、文献和变体都能正确归属。

## 保留跨站查询的可靠性

一题可以出现在不同年份或多张试卷中，保留每个位置。分组、日次或历史题号有冲突时，请给出能区分它们的来源。公开卷面题序优先于题站网页的排序。原题、限制作过显著改动的版本和拆分任务请各自保留。

新增文章索引要说明上游许可、具体版本与改动。`--core` 排除 OI Wiki、CP-Algorithms 两张独立许可的引用表，新增其他许可表时应同步更新构建、版本清单和隔离测试。

[覆盖说明](docs/coverage.md)提供了外部链接复测方法。修正一个误合并时，请同时增加一个应该命中的例子和一个应该保持独立的例子。

## 跟进比赛

下载 [Codeforces](https://codeforces.com/apiHelp) 或 [AtCoder Problems](https://github.com/kenkoooo/AtCoderProblems/blob/master/doc/api.md) 提供的公开 JSON 文件后，可离线查看增量。两个文件的具体入口见[来源](SOURCES.md)。请遵守上游使用和请求频率要求。

```sh
python3 tools/catalog_delta.py cf problemset.problems.json contest.list.json
python3 tools/catalog_delta.py atcoder problems.json contest-problem.json
```

输出中 `new-handle` 表示未收录题号，`new-position` 表示缺少比赛位置，`title` 表示标题变化，`conflict` 表示该位置已经指向其他题。脚本只列出候选，保留原表中的历史记录。核对后再更新表格。


## 发行版本

在下一次发布前，用 `python3 tools/maintain.py upgrade 旧版.sqlite` 核对所有旧号和历史归属。确认变更后再由维护者执行 `python3 tools/maintain.py seal 新标签`，标签采用 `v年.月.日.序号` 格式。重新构建并复测，再按[复现发布包](docs/schema.md#复现发布包)生成公开文件。普通数据修正无需自己签发版本。
