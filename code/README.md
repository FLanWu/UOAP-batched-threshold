# UOAP 可复现实验代码

**数据补充版。** 若解压的是 UOAP-datasets.zip，先阅读 [数据说明](data/README.md)，按需执行 `python3 tools/datasets.py` 恢复数据。原始压缩档已经随数据包提供。NCBI 原记录含两个歧义字符，实验副本由脚本生成。请勿直接将原始压缩档传给 --fasta。

研究无外部误差阈值、单条查询、内存驻留文本上的最优子串。处理单位是字节。配套文档位于完整资料包的 pdf 目录。源码用 C++17、OpenMP 和 Python 标准库，固定 Edlib C++ 源码随附。服务器不需要在线下载依赖。

## Linux 快速验证

先在分配了至少两个线程的计算节点执行以下命令。要求 GCC 支持 C++17 与 OpenMP，Python 3.9 或更新版本。所有测试都应在未开启 Python 优化模式时运行。

```bash
cd uoap
bash build.sh
```

脚本会构建 build/uoap 和 build/verify，并依次做三套校验。evidence 目录中的三个文本文件是本地 Windows、MinGW-w64 GCC 8.1.0、Python 3.12.16、OpenMP 201511 的功能验证记录。Linux 需要重新执行。未附机器计时、编译产物或正式实验结果。

- tests/verify.cpp 对照正向标量动态规划，16,996 组输入，7 个方法共 118,972 次调用（其中 686 组为截断尾块/不可整除专项用例）。测试包含最早终点、同终点最早起点、前缀最优距离、采样窗口、块计数、参数拒绝以及截断尾块与端点归属。
- tools/theory.py 枚举验证 7,524 个网格与 5,506 个分层采样概率算例，然后输出论文的理论数值。
- tests/pipeline.py 检查 180 行小型试验记录、汇总、SVG 结构、错误检测和多记录输入拒绝。临时记录随测试完成自动清理，不用作性能证据。

若使用 CMake，可用以下替代构建方式。默认验证入口为前述 build.sh。

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j 2
(cd build && ctest --output-on-failure)
python3 tools/theory.py
python3 tests/pipeline.py build/uoap
```

## 学校服务器实验

按作业分配调整物理核心数量和绑核环境。试运行和正式实验须用不同目录及独立种子。已存在的结果目录会被拒绝。

```bash
export OMP_PLACES=cores OMP_PROC_BIND=close
python3 tools/run.py --out runs/pilot --n 10000000 --m 64,256 \
  --seed 1701 --cases 2 --warm 1 --reps 3 --threads 1,2,4 \
  --regimes early,late --block 262144 --wave 16 --samples 32,0
python3 tools/summarize.py runs/pilot
```

资源允许时，使用冻结配置运行主实验。默认约需 2 GB 合成输入空间，另留结果空间。

```bash
THREADS=1,2,4,8 bash formal.sh runs/main
```

默认主检验可从 runs/main/paired.csv 筛选 n=100000000、m=256、regime=random、edits=4、S_requested=32、threads=8、ratio=B3_over_D。比值大于 1 表示分母的方法更快，结合 lo95 与 hi95 判断不确定性。D0_over_D 衡量有无预采样的整体影响。K_over_D 是等阈值、等右端点的重叠消融。固定初始上界时，K 的 processed 减 D 的 processed 应等于所有非首块的 U 减所在批次阈值之和。

```bash
python3 tools/run.py --help
python3 tools/run.py --out runs/chr1 --fasta data/chr1.fa \
  --n 100000000 --m 64,256 --cases 20 --seed 91001 --edits 4 \
  --threads 1,2,4,8 --samples 32 --warm 2 --reps 10
python3 tools/summarize.py runs/chr1
```

FASTA 仅收单记录、未压缩的 ACGTN 输入，统一大写，N 按普通字符相等。原始字节流可换为 --raw data/sources。文本从开头截取 n 字节。原始字节模式保留换行。真实语料由数据包还原，不能与合成结果混报。正式配置生成每个查询的一个源片段，并对其执行指定数量的不同位置替换。程序使用真实全局距离，不把替换次数当作标签。程序在固定种子下重新生成相同输入，请同时保留 Python 版本和 SHA-256。

## 单条查询与算法标识

```text
build/uoap METHOD TEXT QUERY BLOCK S FACTOR WAVE THREADS SEED WARMUP REPS
```

TEXT 和 QUERY 为原始文件路径。不要给纯文本模式或查询添加多余换行。BLOCK 是含重叠的块长上限 B，FACTOR 为采样窗口长度相对于 m 的倍数，WAVE 为每批最多块数 G。S 为采样数，零表示上界直接取 m。SEED 是 64 位无符号采样种子，批量运行中它等于文本种子加 1000000007。WARMUP 不写入结果。REPS 每次一行 CSV。线程调度走 OMP_SCHEDULE。串行方法必须使用 1 线程。

|标识|方法|
|---|---|
|M|独立实现的多字全宽 Myers，整段串行|
|B0|整段 Edlib HW，自动阈值|
|B1|整段 Edlib HW，上界 U|
|B2|OpenMP 固定重叠 2m−1，阈值 U|
|B3|原静态 UOAP，重叠 m+U−1，阈值 U|
|K|按批次更新阈值，左边界同 B3|
|D|按批次同时更新阈值和左边界，右端点同 B3|

Edlib 使用 TASK_DISTANCE。各方法先按距离、半开终点归并，再在至多 m+d 个末尾字节中用反向全局 DP 找最早起点。d=m 时返回 [0,0)。只返回一个规范最优区间。上界有效性不依赖抽样是否命中。搜索记录中的 sample_end 是最佳采样窗口结果的全局半开终点，starts 是分层窗口起点列表。未做采样时 sample_end 为 −1。B0 和 M 的 U 为 −1。D 的 O 是初始重叠，ks 记录逐批阈值。processed 统计主搜索所有顶层输入之和，不含样本和重试。RSS 只在 Linux 提供，是进程峰值。total_ms 包含采样、计划、搜索、同步、归并和区间恢复，不含文件读取、启动和日志。

共用输入限制为 1 ≤ m ≤ 8192，m ≤ n ≤ 10^9，2m ≤ B ≤ 10^9，最多 10^7 个块。代码为比较整段 Edlib 保留上述长度上限，不支持流式超大文件。大规模测试前需评估内存，尤其是并列终点很多的重复文本。

## 可手算的跑通示例

```bash
printf %s ABCD > build/p.bin
printf %s ZZABXDZZZZZZZZZZZABCDZZZZZZZZZZ > build/t.bin
for a in K D
do
  ./build/uoap "$a" build/t.bin build/p.bin 12 0 2 2 1 1 0 1
done
```

两者 d=0、start=17、end=21、blocks=5，ks 依次为 4、1、0。K 的 processed=59，D 的 processed=49。

## 统计与文件

raw.csv 逐次写入，COMPLETE 是其 SHA-256。若缺失或不符，不汇总。manifest.json 记录运行参数、平台、CPU、环境变量和二进制哈希。原始输入保留在 inputs。per_query.csv 统计重复计时，summary.csv 统计每个独立查询的中位数，paired.csv 先按查询配对再汇总。每组查询数至少 10 时生成固定种子、5000 次重采样的探索性百分位区间。scale_*.svg 是随线程数变化的自身加速比图。任何不一致均应先复核，不得据此挑选性删除结果。
