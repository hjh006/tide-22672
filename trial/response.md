# 独立试做记录

可见模型标识为 OpenAI Codex（GPT-6），精确构建版本与推理档位未显示。仅读取题面和起始工程。首次读题至最终复测检查的 UTC 记录为 2026-12-23T13:50:30Z 至 2026-12-23T13:52:50Z，含执行及等待。

用双指针计算工作段与占用段之差，连续可用区间按时间顺序成为最大长度树的叶子。每次查询按左子树优先，在长度和绝对网格上下界均可行的首个叶子调用一次原检查器。每次替换清空索引，首次查询再展开。设工作、占用、可用区间数分别为 W、B、F，展开后建树耗时 O(W+B+F+1)，额外空间 O(F+1)。若网格错过全部可行长度的区间，单次查询最坏 O(F+1)。

首次自写负载测试误把最后一个占用日的结束当作起点，漏算了与次日连通的 8 分钟。已按末次占用的实际右端修正期望值，并将检索递归移至类方法消除闭包循环引用。以下为最终公开测试和单独计时的原始输出，均退出 0。未访问隐藏用例。

## 公开测试

```sh
cd starter
python3 -B --version
uname -sm
python3 -B -m unittest -v
python3 -B workload.py
```

```text
Python 3.12.16
Linux x86_64
test_absolute_grid_can_miss_a_long_run (test_candidate.CandidateTests.test_absolute_grid_can_miss_a_long_run) ... ok
test_empty_and_short (test_candidate.CandidateTests.test_empty_and_short) ... ok
test_holiday_cuts_work_and_keeps_next_day_tail (test_candidate.CandidateTests.test_holiday_cuts_work_and_keeps_next_day_tail) ... ok
test_independent_cancellations_do_not_shift_phase (test_candidate.CandidateTests.test_independent_cancellations_do_not_shift_phase) ... ok
test_joined_work_exact_contacts_and_repeated_queries (test_candidate.CandidateTests.test_joined_work_exact_contacts_and_repeated_queries) ... ok
test_known_gap_with_random_grid_and_busy_boundaries (test_candidate.CandidateTests.test_known_gap_with_random_grid_and_busy_boundaries) ... ok
test_lazy_versions_and_fresh_replay (test_candidate.CandidateTests.test_lazy_versions_and_fresh_replay) ... ok
test_load_families_no_point_scanning (test_candidate.CandidateTests.test_load_families_no_point_scanning) ... ok
test_midnight_skip_does_not_cancel_prior_tail (test_candidate.CandidateTests.test_midnight_skip_does_not_cancel_prior_tail) ... ok
test_one_busy_rule_spans_several_work_islands (test_candidate.CandidateTests.test_one_busy_rule_spans_several_work_islands) ... ok
test_half_open (test_existing.Existing.test_half_open) ... ok
test_refresh (test_existing.Existing.test_refresh) ... ok

----------------------------------------------------------------------
Ran 12 tests in 0.006s

OK
long queries 36 none 8 probes 28 expansions 1
shards queries 36 none 8 probes 28 expansions 1
```

<details>
<summary>补充测量，预热后交替七轮，峰值另测</summary>

从题面所在目录执行。计时比较使用改动前的原始基线，仅在此命令中载入。峰值单位为字节。结果仅代表本次运行。

```sh
cd starter
python3 -B - <<'PY'
from time import perf_counter_ns
from statistics import median
import tracemalloc
import engine
from workload import load
from model import Meter

old = {}
exec("\"\"\"Working baseline. Replace its search algorithm without changing the contract.\"\"\"\nfrom model import Calendar, Find, Meter, Replace, expand\n\n\ndef plan(initial: Calendar, script: tuple[Find | Replace, ...],\n         meter: Meter) -> list[int | None]:\n    calendar = initial\n    index = None\n    answers = []\n    for event in script:\n        if isinstance(event, Replace):\n            calendar = event.calendar\n            index = None\n            continue\n        if index is None:\n            index = expand(calendar, meter)\n        first = event.lo + (event.phase - event.lo) % event.step\n        for t in range(first, event.hi - event.duration + 1, event.step):\n            if index.accept(event, t, meter):\n                answers.append(t)\n                break\n        else:\n            answers.append(None)\n    return answers\n", old)
fns = (old['plan'], engine.plan)
for family in ('long', 'shards'):
    args = load(family)
    expected = fns[0](*args, Meter())
    assert fns[1](*args, Meter()) == expected
    times = ([], [])
    for r in range(7):
        for i in (r % 2, 1 - r % 2):
            m = Meter()
            start = perf_counter_ns()
            actual = fns[i](*args, m)
            times[i].append(perf_counter_ns() - start)
            assert expected == actual
    print(family, 'baseline_ns', times[0], 'candidate_ns', times[1],
          'median speedup', round(median(times[0]) / median(times[1]), 2))
    for i, fn in enumerate(fns):
        tracemalloc.start()
        actual = fn(*args, Meter())
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        assert actual == expected
        print(family, ('baseline', 'candidate')[i], 'peak_bytes', peak)
PY
```

```text
long baseline_ns [160569664, 160198319, 154649959, 158296997, 147371403, 179573228, 184090090] candidate_ns [194862, 101022, 104597, 41371, 102954, 40531, 111787] median speedup 1556.02
long baseline peak_bytes 2776
long candidate peak_bytes 2768
shards baseline_ns [280848649, 309313437, 258736454, 260132326, 266479339, 298186560, 261222885] candidate_ns [2878982, 2283209, 2205133, 1800827, 3085142, 2181918, 1747888] median speedup 120.85
shards baseline peak_bytes 431200
shards candidate peak_bytes 533652
```

</details>
