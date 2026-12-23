"""Matched, alternating end-to-end timing with independent expansion counters."""
import argparse
import gc
import hashlib
import importlib.util
import json
import platform
import sys
import time
import tracemalloc
from dataclasses import asdict
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT / 'starter'), str(ROOT / 'tests')]
from corpus import load_case, oracle
from model import Meter
from workload import load

ENGINES = {'baseline': 'starter', 'reference': 'solution/answer', 'trial': 'trial/answer'}
ROUNDS = 7
MIN_SPEEDUP = 3
PROBE_BUDGET = 4


def get_plan(label):
    file = ROOT / ENGINES[label] / 'engine.py'
    spec = importlib.util.spec_from_file_location(f'_bench_{label}', file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module.plan


def check(answers, meter, expected):
    if (type(answers) is not list or answers != expected['answers']
            or any(t is not None and type(t) is not int for t in answers)):
        raise ValueError('wrong benchmark answer')
    if (meter.expansions != expected['expansions']
            or meter.occurrences != expected['occurrences']):
        raise ValueError('expansion mismatch on benchmark')


def measure(plan, args, expected):
    gc.collect()
    meter = Meter()
    started = time.perf_counter_ns()
    answers = plan(*args, meter)
    elapsed = time.perf_counter_ns() - started
    check(answers, meter, expected)
    return dict(elapsed_ns=elapsed, residual_ns=elapsed - meter.expansion_ns,
                **asdict(meter))


def memory(plan, args, expected):
    gc.collect()
    meter = Meter()
    tracemalloc.start()
    try:
        answers = plan(*args, meter)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    check(answers, meter, expected)
    return peak


def describe(samples):
    values = [s['elapsed_ns'] for s in samples]
    mid = median(values)
    return dict(median_ns=mid, mad_ns=median(abs(t - mid) for t in values),
                min_ns=min(values), max_ns=max(values),
                expansion_median_ns=median(s['expansion_ns'] for s in samples),
                residual_median_ns=median(s['residual_ns'] for s in samples),
                max_probes=max(s['probes'] for s in samples),
                expansions=max(s['expansions'] for s in samples))


def benchmark(labels, output):
    plans = {key: get_plan(key) for key in labels}
    results = {'os': platform.system(), 'kernel': platform.release(),
               'machine': platform.machine(), 'python': platform.python_version(),
               'runtime': platform.python_implementation(), 'seed': 7643,
               'timer': 'perf_counter_ns', 'rounds': ROUNDS, 'warmup': 1,
               'min_speedup': MIN_SPEEDUP, 'max_probes_per_query': PROBE_BUDGET,
               'workloads': {}}
    print(json.dumps({k: v for k, v in results.items() if k != 'workloads'}))
    for name in ('long', 'shards'):
        args = load(name)
        record = load_case(name, args)
        encoded = json.dumps(record, separators=(',', ':')).encode()
        expected = oracle(record)
        n = len(expected['answers'])
        series = {key: [] for key in labels}
        data = dict(input_sha256=hashlib.sha256(encoded).hexdigest(),
                    queries=n, budget=n * PROBE_BUDGET, runs=series, summary={})
        print(name, 'input_sha256', data['input_sha256'], 'queries', n)
        data['warmup_runs'] = {}
        for key, plan in plans.items():
            sample = measure(plan, args, expected)
            data['warmup_runs'][key] = sample
            print(name, 'warmup', key, json.dumps(sample))
        for i in range(ROUNDS):
            order = labels if i % 2 == 0 else labels[::-1]
            for key in order:
                sample = measure(plans[key], args, expected)
                series[key].append(sample)
                print(name, i + 1, key, json.dumps(sample))
        for key in labels:
            item = describe(series[key])
            item['peak_traced_bytes'] = memory(plans[key], args, expected)
            data['summary'][key] = item
            item['speedup'] = data['summary']['baseline']['median_ns'] / item['median_ns']
            item['count_ok'] = item['max_probes'] <= data['budget']
            item['speed_ok'] = item['speedup'] >= MIN_SPEEDUP
            print(name, 'summary', key, json.dumps(item))
        results['workloads'][name] = data
    Path(output).write_text(json.dumps(results, indent=2) + '\n', encoding='utf-8')
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', default='bench.json')
    parser.add_argument('--without-trial', action='store_true')
    args = parser.parse_args()
    benchmark(list(ENGINES)[:2 if args.without_trial else 3], args.output)
