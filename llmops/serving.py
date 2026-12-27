"""Back-of-envelope maths for self-hosting: memory, batching, replicas, break-even."""
from __future__ import annotations
import math

BYTES = {"fp16": 2.0, "int8": 1.0, "int4": 0.5}


def weights_gb(params_billion, dtype="fp16"):
    return params_billion * BYTES[dtype]


def kv_gb_per_token(layers, kv_heads, head_dim, bytes_per_value=2):
    """2 tensors (key and value) x layers x heads x head size x bytes."""
    return 2 * layers * kv_heads * head_dim * bytes_per_value / 1e9


def max_concurrency(gpu_gb, weights, kv_per_token, tokens_per_request, usable=0.90, overhead_gb=2.0):
    free = gpu_gb * usable - weights - overhead_gb
    return max(0, int(free / (kv_per_token * tokens_per_request)))


def replicas(requests_per_s, seconds_per_request, concurrency_per_replica, headroom=0.7, minimum=2):
    """Little's law: requests in flight = arrival rate x time in system."""
    in_flight = requests_per_s * seconds_per_request
    return max(minimum, math.ceil(in_flight / (concurrency_per_replica * headroom)))


def break_even_tokens_per_month(gpu_usd_per_hour, gpus, api_usd_per_million):
    """Monthly tokens above which rented GPUs beat an API, before any engineering time."""
    return gpu_usd_per_hour * gpus * 730 / api_usd_per_million * 1e6


def simulate_batching(lengths, slots, continuous):
    """Decode steps needed for a queue of output lengths. Static batches wait for their longest member."""
    if not continuous:
        return sum(max(lengths[i:i + slots]) for i in range(0, len(lengths), slots))
    queue, active, steps = list(lengths), [], 0
    while queue or active:
        while queue and len(active) < slots:
            active.append(queue.pop(0))
        steps += 1
        active = [n - 1 for n in active if n > 1]
    return steps
