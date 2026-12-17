# 数据格式

下载或本地构建的 SQLite 数据库均可用标准 SQLite 打开。本版的 `PRAGMA user_version` 为 `2`。UTF-8 TSV 是维护入口，SQLite、JSONL 和比赛页是同一份数据的不同输出。

## 一道题和它的几个编号

`luogu:P1600` 和 `uoj:261` 各有一条 `site` 记录。两者的 `id` 均为 `luogu:P1600`。如果一本书引用的是 `ch:6303`，引用保留这个编号，也能从另外两个题号反查这本书。

| TSV | SQLite | 每行表达的事实 |
| --- | --- | --- |
| [sites](../data/sites) | `site(handle,id,title,url)` | 一条带来源的编号或书目定位。生成时加入 `id`。 |
| [same](../data/same) | `same(handle,same_as,basis)` | 两个编号指向同一道题及其对应依据。 |
| [contests](../data/contests) | `contest(event,day,task,handle,source)` | 某道题在一场比赛中出现。 |
| [refs](../data/refs) | `citation(work,section,locator,handle,source)` | 一篇文章、一章书或一份训练材料在具体位置提到了它。 |
| [topics](../data/topics) | `topic(handle,topic)` | 原站标签或题库原有分类。 |
| [variants](../data/variants) | `variant(handle,original,relation,source)` | 相关版本与原题各自独立。 |

- `problem(id,title)` 为生成的题目主表。沿 `same_as` 找到的最后一个编号作为当前 `id`。每个编号只允许一个直接目标，链不允许成环。没有对应时自成一条。合并、拆分或纠错会改变部分 `id` 的归属。长期关联用 `pid`，同时保留当时的 `handle` 与发布版本，以便将来区分拆开的条目。
- `lookup(term,id)` 支持题号和比赛位置的精确查找。`term` 以 Unicode NFKC 规范化，忽略大小写与空格。程序应保留所有候选。`show` 仅在能确定单条结果时成功，多条或零条时退出码为 `2`。
- `appearances` 和 `bibliography` 是视图，分别在 `contest`、`citation` 的字段前增加题目 `id`。
- `day` 中 `D1` 表示第一天，`-` 表示单日或未记。`task` 保留原题位符号，如 `2`、`C`、`D1` 或档案代码。`-` 表示顺序尚未确定。一场比赛内，同一题只记一次，已知题位只接受一道题。
- `strengthened` 为加强版，`simplified` 为简化版，`part-1` 和 `part-2` 为拆题，`subtask` 为独立收录的子任务，`standard-io` 为改用标准输入输出的版本。`modified-limits` 和 `modified-grader` 表示限制或交互评测方式变动。`modified-input`、`modified-output` 和 `modified-format` 分别记录输入、输出及其他格式变化。索引中的同题指向共同的题目出处，不保证数据、时限或评测方式完全相同。

常见的编号差异包括 `loj:180` 使用展示号，`usaco:837` 使用 `cpid`，`uva:455` 是题号而 `uva-internal:396` 是网址参数。`ch:6303` 是书中 CH 号，`acwing:` 和 `acwing-page:` 分别记录题号与页面编号。`ioi:2008/fsh` 沿用官方代码，`noi:` 与 `noip:` 可作没有在用题站的历史档案定位。

`yukicoder:515` 与 `yukicoder-internal:1408` 指同一题。`timus:1283` 是普通题号，`timus-contest:10/1` 是比赛内号。`cses-poi:527` 与 `cses:527` 使用不同编号范围。显示号、内部号和历史号混用会导致查错题。

`batch` 和 `show` 只接受精确标识。`search` 也可按题名寻找候选。若 AtCoder 的旧链接把题位误写为任务代码，搜索可以根据相符的比赛和题位给出候选。比如 ABC235 Ex 的实际任务代码是 `abc235_h`，旧写法 `abc235_Ex` 对应的 URL 不会被精确查询认作有效链接。

`build --core` 省去 `oi-wiki.tsv` 和 `cp-algorithms.tsv`，其余公开表相同。`stats` 里的 `multiple_handles` 统计带多个编号的条目，同一题站的内部号也计入。跨版本关联请保存来源编号和所用版本，合并后重新解析题号可得到新的主键。

## 长期编号与历史

`catalog(handle,pid,id,title,url)` 是查各站题号最方便的视图。`pid` 格式为 `OPI-` 加八位数字。同一题有多个题号时，它们指向同一个现行 `pid`。每一版仍保留可读的展示键 `id`，它可能随选择的题站改变。

| 维护文件 | SQLite 表或视图 | 用途 |
| --- | --- | --- |
| [assignments](../data/identity/assignments.tsv) | `identity(pid,id)` | 第二版各来源编号的起始归属。构建时重放后续变更，得到当前归属。 |
| [changes](../data/identity/changes.tsv) | `identity_change` | 依次记录新题 `issue`、补号 `attach`、合并 `merge`、拆分 `split`。一次拆分的多行共用同一序号。 |
| [checksums](../data/identity/checksums.tsv) | `checkpoint` | 每个版本包含的最后一个变更序号及历史文件截至该位置的摘要。 |
| [separate](../data/identity/separate.tsv) | `separation` | `different` 明确区分，`hold` 暂时无法判同。两者都阻止无意合并。 |
| 自动生成 | `redirect(old_pid,pid)` | 旧号通往当前编号的所有路径终点。 |
| 自动生成 | `resolved(requested,pid,id)` | 现行号及旧号均可查。一次请求可能对应多行。 |

例如旧编号 `OPI-00056548` 曾同时包括 IOI 2002 的 Batch Scheduling 和较小数据范围的版本。拆开后旧号返回两个候选。已知当时存的是 `poj:1180` 时，可以精确找回原题。只有旧号时不能任选一个。

```sh
python3 index.py history OPI-00056548
python3 index.py compare 'POJ 1180' 'LOJ 10185'
python3 index.py compare 'POJ 1180' 'LOJ 10184'
```

`history` 返回 `current`、`merged`、`split` 或 `unknown`。`compare` 返回 `same`、`variant`、`different`、`unresolved`、`unknown` 或 `ambiguous`。即使现用编号不同，仍可能是尚未建立对应的同一题。只有明确核准的区别才返回 `different`。

## 选题与出现位置

[来源表](../data/scope/sources.tsv)的 `source_id` 选定一组比赛或资料，`expected` 是预期出现次数。`includes` 给出完整场次名或「作品/章节」的匹配规则，使用区分大小写的 shell 通配符，多个规则用竖线分隔。每条规则都要覆盖实际记录，不能重叠。

[逐项清单](../data/scope/positions.tsv)中的 `handle` 记录选定的题号。构建时与比赛或引用里的 `listed_handle` 按当前身份一一核对。两者可以是同一题的不同编号。每个题位或引用都须有来源，不能把同页多次出现压成一行。

- `selected_source` 是来源表。`source_position` 增加 `listed_handle` 和原始出处 `source`。
- `target_reason` 列出每次入选的 `pid`、来源、组别或章节、位置与原编号。`target` 每个 `pid` 一行，`sources` 统计不同来源数，`positions` 统计出现次数。
- 用自己的题库比对时参考[离线核对](targets.md)。`targets.jsonl.gz` 仅包含公开范围的 `pid`、`id`、`title`、`sources`、`selected_by` 以及相关的 `identity_review`。

## 用 SQL 查询

从一届 ICPC 决赛反查同题的全部总决赛位置。

```sql
SELECT event, task, id FROM appearances
WHERE id = (SELECT id FROM site WHERE handle = 'icpc-wf:2022/W')
  AND event LIKE 'ICPC World Finals %'
ORDER BY event, task;
```

从一个外站号找其他站点的编号和链接。

```sql
SELECT handle, title, url
FROM site
WHERE id = (SELECT id FROM site WHERE handle = 'uoj:261')
ORDER BY handle;
```

查找某年比赛里被 OI Wiki 引用的题目。按题目去重，每题保留所涉及的篇章数。

```sql
SELECT a.day, a.task, a.id, p.title, count(DISTINCT b.section) AS articles
FROM appearances AS a
JOIN problem AS p ON a.id = p.id
JOIN bibliography AS b ON a.id = b.id
WHERE a.event = 'NOIP 2016 提高组' AND b.work = 'OI Wiki'
GROUP BY a.day, a.task, a.id, p.title
ORDER BY a.day, CAST(a.task AS INTEGER);
```

有一份自己的公开题号列表时，可以只找还没收录的题目。示例用临时值模拟两条已有记录。实际接入时将 `mine` 换成自己的表。

```sql
WITH mine(handle) AS (VALUES ('uoj:261'), ('luogu:P1850'))
SELECT a.day, a.task, a.id, p.title
FROM appearances a JOIN problem p USING (id)
WHERE a.event = 'NOIP 2016 提高组'
  AND NOT EXISTS (
    SELECT 1 FROM mine m JOIN site s ON s.handle = m.handle
    WHERE s.id = a.id
  )
ORDER BY a.day, a.task;
```

## JSON Lines 和批量解析

`oi.jsonl.gz` 解压后每行一个 JSON 对象，按 `id` 排序。对象和 `python3 index.py --json show 题号` 使用相同的字段。`pid` 是现行编号，`former_pids` 仅列出能唯一指向本题的旧编号。`selected_by` 记录入选位置，未入选时为空数组。`sites` 保存所有编号，`events`、`references`、`topics` 和 `variants` 分列不同关系。变体从两个方向都能查到，字段顺序仍是变体指向原题。需要逐条核对 `same_as` 时使用 SQLite 或 TSV。

```python
import gzip
import json

with gzip.open("oi.jsonl.gz", "rt", encoding="utf-8") as stream:
    for line in stream:
        problem = json.loads(line)
        if any(s["handle"] == "uoj:261" for s in problem["sites"]):
            print(problem["id"], problem["events"])
            break
```

`batch` 接受标准输入，每行一个题号、网址或题位，按原序输出 `input`、`status`、`ids` 和 `pids`。`ok` 表示结果唯一，`unknown` 表示暂无记录，`ambiguous` 表示至少两个候选。题名请用 `search` 按子串查找。单独输入 `P1600` 不会默认指定某家 OJ。

`dedup` 也按行读取。成功匹配的条目按 `pid` 归组，并保留行号与原输入。无法解析或存在歧义的行保留在 `review`。`identifiers.tsv.gz` 为不依赖 SQLite 的简表，列为 `reference`、`pid`、`status`。`reference` 既可以是规范来源编号，也可以是长期编号。`split` 会有多行，请保留全部结果。

## 复现发布包

```sh
python3 tools/release.py
cd dist/release
shasum -a 256 -c SHA256SUMS
```

`manifest.json` 包含表行数、版本号及各个源 TSV 的 SHA-256。不同 SQLite 或 zlib 版本可能使压缩包的字节不同。跨环境可比较源文件摘要、各表行数和解压后的 JSONL。
