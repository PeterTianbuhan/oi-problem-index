# 本地补充引用

已发布的索引可以独立使用。以下两种导入完全离线，用来查询你有权使用的本地资料。先读上游当前许可，特别是 [USACO Guide](https://github.com/cpinitiative/usaco-guide) 的非商业限制与 [SFOI](https://github.com/SFOI-Team/luogu-problem-list) 的附加条件。脚本不会下载、上传或替你执行上游要求的操作。

在仓库根目录执行，按需选择其中一种。将示例路径改为你自己的资料目录，`--revision` 使用所读版本的 Git 提交号。

```sh
python3 index.py build

python3 tools/import_refs.py usaco ../usaco-guide/content \
  --revision "$(git -C ../usaco-guide rev-parse HEAD)"
python3 tools/import_refs.py sfoi ../luogu-problem-list/list.md \
  --revision "$(git -C ../luogu-problem-list rev-parse HEAD)"

python3 index.py --db local/enriched.sqlite build \
  --extra-refs local/usaco.tsv --extra-refs local/sfoi.tsv
python3 index.py --db local/enriched.sqlite show '洛谷 P1600'
```

只导入一种时删去另一项 `--extra-refs`。匹配以已知网址或明确的站点题号为准，`unresolved` 表示未匹配的引用。不会按题名猜测。输出位于 Git 忽略的 `local/`，请勿提交或混入公开发布包。`tools/release.py` 始终从版本化的公开表重新构建。
