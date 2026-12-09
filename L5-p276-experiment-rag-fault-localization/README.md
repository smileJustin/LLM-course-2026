# L5 第 276–281 页：RAG 故障定位实验（自行重建版）

课件第 280 页提到的官方实验包（`run_lab.py`、`requirements-win-py312.lock.txt`、verified 记录）我手头没有，
这里是按课件第 269–281 页的描述自己重建的最小版本，使用课件指定的三个真实组件：

- Docling（docling-slim 2.148.0）解析 DOCX 原件，保留表格网格；
- Qdrant Local（qdrant-client 1.20.0，内存模式）做稀疏向量检索与 payload 过滤；
- Haystack（haystack-ai 3.4.1）把 retrieve → assemble → evaluate 连成 Pipeline 并保存各站输出。

原件内容是合成的：编号、日期、金额、角色范围取自课件，条款措辞由本人补写。

## 文件

| 文件 | 说明 |
|---|---|
| `make_sources.py` | 生成十份 DOCX 原件及其检索属性 |
| `run_lab.py` | 解析、建索引、运行各场景，写出 01–06 产物和 `summary.json` |
| `verify_score.py` | 不经过 Qdrant，用词项计数手算点积，与检索分数核对 |
| `requirements.txt` | 四个直接依赖的版本 |
| `requirements-linux-py313.lock.txt` | 本次实跑环境的完整 `pip freeze` |
| `runs/replay/` | 本次实跑记录：12 个场景目录和 `summary.json` |

## 运行

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt        # Windows: .venv\Scripts\pip
.venv/bin/python run_lab.py --out runs/replay            # 课件的五组
.venv/bin/python run_lab.py --out runs/replay --extras   # 另加七组补充对照
.venv/bin/python run_lab.py --out runs/one --scenario drop_retrieval
.venv/bin/python verify_score.py runs/replay/normal
```

每个场景目录下：`sources/`（原件）、`01_parse.json`、`02_index.json`、`03_request.json`、
`04_retrieval.json`、`05_assembly.json`、`06_answer.json`。
为节省空间，`runs/replay/` 里只保留了 normal、x_date_0814、x_date_0815 三组的 `sources/`，
其余场景的原件与 normal 完全相同，重跑时会重新生成。

本次实跑环境：Linux x86_64，Python 3.13.18（课件为 Windows x64、Python 3.12.14）。
同一环境重复运行两次，02、04、05、06 产物逐字节相同。
