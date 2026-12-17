# 一道题只补一次

例如一起整理安徽、湖南 2017 年的省选题。两份卷子各六题，实际用的是同一组题目。只需查清六道题是否已经收录。

在仓库根目录先执行 `python3 index.py build`，或把下载的 SQLite 解压到 `dist/oi.sqlite`。以下命令只读本地文件。

## 选一份卷子或一本书

```sh
python3 tools/targets.py --edition 'AHOI 2017' --edition 'HNOI 2017'
python3 tools/targets.py --source noi --source ybt --source tedukuri
python3 tools/targets.py --source noip --work 'OI Wiki'
```

- `--edition` 选[已列入范围的比赛](../data/scope/positions.tsv)的完整场次名，组别和轮次也写全。大小写和空格不影响匹配。
- `--source` 选[来源编号](coverage.md)，如 `csp`、`ioi`、`ybt`。`--work` 选 `citation.work` 中的作品名，也可用于[额外的本地资料](local.md)。
- 多个选项取并集，重复出现不重复计数。不指定范围时选用默认的全部赛事和训练资料。
- 加 `--json` 得到逐题记录。`selected_by` 保存所有入选位置，一本书有多处引用也只算一个来源。

## 对照已有题号

准备一份以制表符分隔的表。每行给出自己的题号、可精确查到的来源编号或题位、两者的关系。例如你已核准 A17 为《队长快跑》，另有一道和《抛硬币》相似的练习暂未核实。

```tsv
local_id	reference	relation
A17	loj:2022	exact
A17	luogu:P3725	exact
A21	HNOI 2017 D2 T3	candidate
```

可以直接在 shell 中生成这份示例。

```sh
mkdir -p local
printf 'local_id\treference\trelation\nA17\tloj:2022\texact\nA17\tluogu:P3725\texact\nA21\tHNOI 2017 D2 T3\tcandidate\n' > local/example.tsv
python3 tools/targets.py --edition 'AHOI 2017' --edition 'HNOI 2017' --inventory local/example.tsv
```

这次有 12 个题位、6 道题。A17 的两个来源编号只算一道已有题，A21 所指的题待核，剩下四道尚未找到对应。

| 输入关系 | 含义 |
| --- | --- |
| `exact` | 已确认与该版本同题 |
| `candidate` | 有线索，仍待核对 |
| `variant` | 题意相近，但输入输出、限制、交互方式等有变化 |
| `related` | 可以用于同类训练，尚不能替代原题 |

## 怎样读结果

| 结果 | 含义 |
| --- | --- |
| `covered` | 能唯一对应到已确认的本地题号 |
| `review` | 可能已有、多题号冲突、版本不同，或存在未解决的身份问题 |
| `unmatched` | 本次清单中未找到对应，仍须在实际入库前核对当前题库 |

加上 `--json` 可读到 `local` 中的本地题号、`flags` 中的疑点、`other_versions` 中的其他版本。`unresolved` 单独列出查不到的输入和不能唯一定位的旧编号。这些输入不会直接计为已有。若一题已有确切对应但另有一个未核准的外站号，结果仍保留 `identity_review`。

题目身份、题包是否齐备、能否使用第三方材料、线上能否提交需要分别核对。核对工具不联网，也不会把本地清单写入公共数据库。自己的表和核对结果请保存在被 Git 忽略的 `local/` 或仓库外。
