# Benefits and Applicability Boundaries of Batched Threshold Updating for Optimal Approximate Substring Matching on Long Texts

本仓库提供同名论文的实现、查询与答案数据、计时记录和结果汇总。研究考察块并行近似子串匹配中，可行上界如何在批边界被继续收紧，以及由此产生的收益在哪些条件下成立。

## 目录

- `code/`：C++17/OpenMP 实现、Edlib 源码、工具和测试；
- `code/data/`：查询集、答案、数据说明和较小的生成输入；
- `results/final/`：原始计时、汇总、配对结果、manifest 和日志；
- `results/revision/`：返修补充实验（模式长度扫描、截断尾块测试、阈值轨迹与统计）；
- `scripts/`：分析与运行校验脚本；返修脚本见 `scripts/revision/`。

仓库不含服务器登录账号、密码、私钥或本地监控脚本。

## 主要结果

- 主配置：\(n=10^8\)、\(m=256\)、8 线程、\(S=32\)；
- D 相对静态 B3 的配对中位比为 1.231（95% 重采样区间 1.112--1.597）；
- K 相对 B3 为 1.282，K/D 为 1.006；
- 单线程 K 相对 B3 为 1.271；
- chr1 和 sources 上 B3/D 为 1.437 和 1.541，前部查询为 2.139；
- \(m=64\) 时没有收益（B3/D = B3/K = 0.999）；
- 块长与批大小消融中，\(G=64\) 时 B3/D 为 1.243，1 MiB 块时为 1.241；
- 校验规模为 16,996 组输入、118,972 次方法调用、534,407 次检查（含 686 组截断尾块/不可整除用例），结果通过；
- 模式长度扫描（10 个种子，8 线程，S=32）：m=64 时 B3/D 均值为 0.999；m=128、256、512 分别为 1.277、1.371、1.541；
- 线程扩展（5 个种子，8/16 线程 G=16，32 线程 G=32）：16 线程相对 8 线程为 1.99 倍，32 线程 B3 为 3.25 倍、K/D 约 3.9 倍；
- 活跃字插桩（5 个查询，单线程）：B3/K 活跃 64 位字操作数中位比为 1.52（范围 1.06--2.91），K/D 为 1.0001；
- 大长度截断尾块运行（n=99,700,000，5 个种子）：尾块 225,880--227,400 字节（86--87% B），答案不一致 0，B3/D 中位比 1.374，K/D 为 1.021。

具体数值和逐查询记录见 `results/final/result_tables.md` 和 `results/final/runs/`。返修补充实验（截断尾块测试、模式长度扫描、批阈值轨迹与查询级统计）见 `results/revision/`，其中 `m_sweep/manifest.json` 与 `m_sweep/answer_check.json` 记录了参数和零答案不一致校验。

## 数据与复现

仓库包含全部查询文件、查询/答案 CSV、pilot 文本、最终运行的原始计时和日志。以下较大的源数据不随仓库分发：

- `data/original/chr1.fna.gz`（约 65 MB）；
- `data/original/sources.100MB.gz`（约 24 MB）；
- 主实验的 20 份 `t*.bin`（解压后约 2 GB）。

官方来源和生成方法见 `code/data/README.md`。下载压缩文件并放入 `code/data/original/` 后，可按以下命令构建和运行：

```bash
cd code
bash build.sh
python3 tools/datasets.py
bash formal.sh runs/main
python3 tools/datasets.py --check-run runs/main
python3 ../scripts/server/verify_all.py runs
```

## 第三方材料

Edlib 采用 MIT 许可，见 `code/vendor/LICENSE` 和 `code/vendor/PROVENANCE.md`。
