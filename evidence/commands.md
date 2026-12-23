# 实际命令与原始记录

下列命令的工作目录均为项目根。标准输出和错误输出均由进程实际产生。保留的文本没有改写输出内容。基准及全量复跑会写入当前目录，不要将新记录覆盖 evidence 中的初始实测。下方列执行命令与对应留档文件，便于定点核查。

| 命令 | 原始记录（相对 evidence） | 实际结果 |
|---|---|---|
| `python3 -B calibrate.py` | calibration.txt | 最初校准，试做前预热一次并测 3 轮，保留初始输出 |
| `python3 verify.py --all` | verify.txt、report.json | 退出 0。其自身也运行一组基准，所生成的 bench.json 全部原样数据在 report.json 的 timings 下 |
| `python3 bench.py` | bench.txt、bench.json | 退出 0。独立的一组预热、七轮交替和单独内存走查 |
| `python3 replay_patch.py` | patch.txt | 退出 0。检查两份差异，分别在干净副本覆盖文件后跑单测和公开负载 |

运行环境的实际输出见 environment.txt，执行命令如下。

```sh
uname -srm
python3 -VV
python3 -B -c "import platform,sys; print(platform.python_implementation()); print(sys.version_info[:3]); print('dependencies: Python standard library')"
```

本次先运行全量入口，再独立运行基准。每个命令由子进程执行，使用二进制文件接收原始标准输出，标准错误合入同一文件。先将全量入口输出的 report.json 原样移入 evidence，并核对当时 bench.json 与其中的 timings 完全相同。独立基准运行后再把新生成的 bench.json 原样移入 evidence。比对计时请从同一轮实验取数。

每份基准记录都保留了 2 个负载 × 3 份实现的 6 个预热样本，另有 2 × 3 × 7 个正式计时样本。warmup_runs 只反映首次调用这组负载，不计入中位数。每轮的 elapsed_ns 包含 expansion_ns。内存走查独立于七轮用时。操作系统调度、CPU 状态、自动垃圾回收和解释器版本都可能影响计时，不要求不同复跑间的绝对纳秒数和峰值相同。
