# 文件来源、依赖和使用边界

这是一个独立创作的合成编程评测任务。全部规则、案例、计数和文案均围绕虚构的设备日历制作。没有采集真人日程、生产日志、客户系统代码、客户原文、付费素材、账号或凭据。未引入任何现成竞赛题、第三方工程或第三方模型权重。

| 路径 | 来源和形成方式 |
|---|---|
| README.md、task.md、RUBRIC.md、SOURCES.md | AI 辅助原创的使用说明、题面、判据和来源记录。 |
| starter/engine.py、model.py、test_existing.py、workload.py | 本题独立编写的基线、冻结公共接口、初始公开测试和程序化合成日历生成器。 |
| solution/answer/engine.py、test_candidate.py、solution/analysis.md | 本题原创参考解、测试与论证。solution/changes.patch 以原版和参考解逐行生成。 |
| tests/corpus.py、faults.py、probe.py | 本题独立的整数分钟判定、故障对照变换和候选进程计量。不取试做答案生成期望结果。 |
| bench.py、verify.py、calibrate.py、replay_patch.py、reviews.json | 本题编写的基准、验收、校准、补丁一致性脚本及 AI 逐项审阅记录。 |
| trial/task.md、response.md、answer/engine.py、answer/test_candidate.py | 题面原样副本，独立模型接收相同题面的原始答复和最终试做文件。调用标识与可核实边界见 trial/SCORE.md。 |
| trial/changes.patch、trial/SCORE.md | 由授权使用的同题原版和试做文件生成差异，并依据实际输出及代码审阅评分。 |
| evidence/ 下各项 | 冻结清单、真实执行的命令记录、终端输出和程序生成的 JSON 报告。SHA256SUMS 由最终文件计算。 |

运行时只依赖 Linux 上已有的 CPython 3.12 标准库，由运行方自行提供。Python 运行时、标准库及系统工具均不随本题再分发，原有权利归原权利人。模型服务仅在创作及试做时使用，离线复跑无需模型、联网、API 或任何密钥。没有将第三方资产作为可再许可素材放入本题。

在交付方依法持有且可授予的权利范围内，允许接收方为合法用途复制、运行、评测、改写加工本题材料，以及用于符合适用生成服务条款的 AI 训练与评测。上述范围受适用法律及生成服务条款限制，包括不得将适用限制的服务输出用于开发与 OpenAI 竞争的模型。此说明不授予无限制的下游训练权、独占权、第三方权利或超出实际持有范围的再许可权。没有声称接收方已经确认任何特定模型用途。

## 运行依赖许可核对

实测 CPython 3.12.16。解释器和标准库由运行方提供，按 Python Software Foundation License Version 2 及各组件适用的附带许可使用。原文与第三方组件说明见 https://docs.python.org/3.12/license.html 。包内没有复制解释器、标准库或操作系统组件。本题生成内容的使用边界另见 https://openai.com/policies/terms-of-use/ 。
