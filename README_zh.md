# Benefits and Applicability Boundaries of Batched Threshold Updating for Optimal Approximate Substring Matching on Long Texts

本仓库提供同名论文的实现、查询与答案数据、计时记录和结果汇总。研究考察块并行近似子串匹配中，可行上界如何在批边界被继续收紧，以及由此产生的收益在哪些条件下成立。

## 目录

- `code/`：C++17/OpenMP 实现、Edlib 源码、工具和测试；
- `code/data/`：查询集、答案、数据说明和较小的生成输入；
- `results/final/`：原始计时、汇总、配对结果、manifest 和日志；
- `scripts/`：分析与运行校验脚本。

仓库不含服务器登录账号、密码、私钥或本地监控脚本。

## 主要结果

- 主配置：\(n=10^8\)、\(m=256\)、8 线程、\(S=32\)；
- D 相对静态 B3 的配对中位比为 1.231（95% 重采样区间 1.112--1.597）；
- K 相对 B3 为 1.282，K/D 为 1.006；
- 单线程 K 相对 B3 为 1.271；
- chr1 和 sources 上 B3/D 为 1.437 和 1.541，前部查询为 2.139；
- \(m=64\) 时没有收益（B3/D = B3/K = 0.999）；
- 块长与批大小消融中，\(G=64\) 时 B3/D 为 1.243，1 MiB 块时为 1.241；
- 校验规模为 16,310 组输入、114,170 次方法调用、511,702 次检查，结果通过。

具体数值和逐查询记录见 `results/final/result_tables.md` 和 `results/final/runs/`。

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
