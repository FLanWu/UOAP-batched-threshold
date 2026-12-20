# UOAP 实验数据集

2026-12-14 整理。用于单模式、按字节计算 Levenshtein 距离的最优子串实验。所有相对命令从 uoap 目录执行。这里记录数据及匹配核验，不含服务器性能结果。

## 数据一览

|目录|背景文本|查询|用途|
|---|---|---|---|
|datasets/pilot|2 份独立四字符文本，各 10,000,000 字节|8 条|验证集。模式长 64、256，各自覆盖早、晚源位置|
|datasets/main|20 份独立四字符文本，各 100,000,000 字节|40 条|合成主实验。每份文本各配一条 64 字节和一条 256 字节查询|
|datasets/chr1|NCBI GRCh38.p14 第 1 号染色体，248,956,422 个字符|40 条|用归一化后前 100,000,000 个字符做真实文本复核|
|datasets/sources|Pizza & Chili SOURCES 100 MiB，共 104,857,600 字节|40 条|用原始文件前 100,000,000 字节做跨语料复核|

两份真实文本各有 20 个查询种子。每种模式长度各生成 20 个查询，不代表 20 份独立语料。所有 128 个查询由实验脚本派生，公开来源提供的是背景文本。真实文本的样本量解释限于该固定文本上的查询变异。

## 本地文件与便携包

本仓库保留验证集文本、全部查询、查询清单、核验结果及程序；不包含 `data/original/` 中的 `chr1.fna.gz`（约 65 MB）和 `sources.100MB.gz`（约 24 MB），也不包含可生成的 20 个主实验 `t*.bin`。请从下文的官方链接下载两个原始压缩档，并按说明还原 `chr1.fa`、`sources` 和主实验文本；运行 `python3 tools/datasets.py` 前需预留约 3 GB 空间。现有文件与预期不一致时脚本会报错。

```bash
cd uoap
python3 tools/datasets.py
bash build.sh
```

若只需两份真实数据，运行 `python3 tools/datasets.py --sets chr1 sources`。在正式实验中，原有驱动会按同一套生成逻辑把实际使用的输入另存到结果目录。磁盘紧张时可不预先还原 main。原始文本与查询通过 SHA-256 验证，无需从网络重新下载。原始数据再分发须遵守各来源的许可。

## 数据来源与清洗

### 人类参考序列

使用 [NCBI RefSeq NC_000001.11](https://www.ncbi.nlm.nih.gov/nuccore/NC_000001.11) 的 [GRCh38.p14 原始单记录压缩文件](https://ftp.ncbi.nlm.nih.gov/genomes/all/GCF/000/001/405/GCF_000001405.40_GRCh38.p14/GCF_000001405.40_GRCh38.p14_assembly_structure/Primary_Assembly/assembled_chromosomes/FASTA/chr1.fna.gz)。原件保留在 original/chr1.fna.gz。去掉标题与换行、转大写后，原序列 MD5 为 `6aef897c3d6ff0c78aff06ac189178dd`，与 [GA4GH refget](https://www.ga4gh.org/document/start-up-guide-refget/) 的示例一致。

原序列含两个超出既有 ACGTN 解析器的歧义字符。生成实验副本 chr1.fa 时，将零基位置 248752513 的 M 和 248755121 的 R 分别替换为 N，保留全长和坐标。除标题与大小写外无其他变更。N 只与 N 相等。两处都在一亿字符前缀之外，因此本实验前缀与原序列逐字符相同。另行比对 [UCSC hg38 chr1](https://hgdownload.soe.ucsc.edu/goldenPath/hg38/chromosomes/) 的大写序列，与归一化后全长一致。若另做全长实验，需在论文说明这两处映射并重新生成对应查询。

### 源代码语料

使用 [Pizza & Chili 来源说明](https://pizzachili.dcc.uchile.cl/texts/code/) 的 [sources.100MB.gz](https://pizzachili.dcc.uchile.cl/texts/code/sources.100MB.gz)，保存在 original/sources.100MB.gz。该语料由 Linux 2.6.11.6 和 GCC 4.0.0 的源代码拼接而成。解压后命名为 sources。直接按字节读取，保留大小写、换行和所有其他字节。结果表示整个拼接字节流的匹配，不代表限定在单个源文件内的匹配。

### 合成数据和查询

Python 的 random.Random(seed).randbytes(n) 各字节按模 4 映射到 A、C、G、T。验证种子 1701 至 1702，正式种子 71001 至 71020。两份真实数据使用种子 91001 至 91020。数据生成环境为 Python 3.13.13。跨版本复现以每个查询及输入的摘要为准。

源位置 early、late 分别来自合法起点的前、后约 10%，random 从全部合法起点抽取。FASTA 查询源片段排除 N。随后在查询的 4 个不同位置替换字符，文本不变。四字符查询从 ACGT 中排除原字符再抽取，源代码查询从小写英文字母中排除原字节再抽取。**4 次替换只保证存在距离至多为 4 的候选。** 实际距离和区间以核验结果为准。

## 文件字段与正确性

每一组的 queries.csv 记录背景文件、查询文件、n、m、种子、源位置类型、替换次数、源区间和两个 SHA-256。路径相对 data 目录。input_sha256 对应实际搜索的 n 个字节，FASTA 不计标题和换行。source_start 和 source_end 描述提取位置，不能当作算法应返回的坐标。

answers.csv 记录匹配答案，使用整段 Edlib HW 与独立全宽 Myers 核对距离和终点，两者共用反向动态规划恢复起点。平局时先选最早终点，再选最早起点。坐标为零基半开区间。可运行以下命令重算。默认只复核 14 个样本，加 --all 核对全部。输出文件必须尚不存在。

```bash
python3 tools/check_dataset.py --all --out build/rechecked.csv
cmp data/answers.csv build/rechecked.csv
```

## 接入原实验脚本

根据分配到的物理核数调整线程列表。以下命令的输出目录必须为空缺。合成主实验和外部验证各写一份清单。--check-run 检查实际查询集合、背景与模式摘要、采样种子和源位置是否与本批清单完全一致。

```bash
THREADS=1,2,4,8 bash formal.sh runs/main
python3 tools/datasets.py --check-run runs/main

python3 tools/run.py --out runs/chr1 --fasta data/chr1.fa \
  --n 100000000 --m 64,256 --cases 20 --seed 91001 --edits 4 \
  --threads 1,2,4,8 --samples 32 --warm 2 --reps 10
python3 tools/datasets.py --check-run runs/chr1
python3 tools/summarize.py runs/chr1

python3 tools/run.py --out runs/sources --raw data/sources \
  --n 100000000 --m 64,256 --cases 20 --seed 91001 --edits 4 \
  --threads 1,2,4,8 --samples 32 --warm 2 --reps 10
python3 tools/datasets.py --check-run runs/sources
python3 tools/summarize.py runs/sources
```

若更改有效文本长、查询长度、种子、源位置类型或替换次数，查询集合将发生变化，不能沿用此处答案或要求通过原清单检查。
