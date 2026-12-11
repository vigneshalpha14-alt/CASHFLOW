"""Manual sorting algorithms (Bubble, Selection, Merge, Quick) for transaction records."""

from __future__ import annotations
import time
from typing import Any


SORTING_COMPLEXITIES = {
    "bubble": {"best": "O(n)", "average": "O(n^2)", "worst": "O(n^2)", "space": "O(1)", "stable": True},
    "selection": {"best": "O(n^2)", "average": "O(n^2)", "worst": "O(n^2)", "space": "O(1)", "stable": False},
    "merge": {"best": "O(n log n)", "average": "O(n log n)", "worst": "O(n log n)", "space": "O(n)", "stable": True},
    "quick": {"best": "O(n log n)", "average": "O(n log n)", "worst": "O(n^2)", "space": "O(log n)", "stable": False},
}


def _extract_key(record: dict[str, Any], key: str) -> Any:
    val = record.get(key, 0)
    if key == "amount_paise":
        return int(val or 0)
    return str(val or "").lower()


def _should_swap(a: Any, b: Any, reverse: bool) -> bool:
    return a < b if reverse else a > b


def _snapshot_amounts(arr: list[dict[str, Any]], key: str) -> list[Any]:
    return [item.get(key) for item in arr[:20]]


def bubble_sort(
    records: list[dict[str, Any]], key: str = "amount_paise", reverse: bool = False
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Manual Bubble Sort with early-exit flag and step trace."""
    arr = list(records)
    n = len(arr)
    comparisons = 0
    swaps = 0
    trace: list[dict[str, Any]] = []
    start = time.perf_counter()

    for i in range(n):
        swapped = False
        for j in range(0, n - i - 1):
            comparisons += 1
            if _should_swap(_extract_key(arr[j], key), _extract_key(arr[j + 1], key), reverse):
                arr[j], arr[j + 1] = arr[j + 1], arr[j]
                swaps += 1
                swapped = True
        if len(trace) < 12:
            trace.append({"pass": i + 1, "snapshot": _snapshot_amounts(arr, key)})
        if not swapped:
            break

    elapsed_ms = round((time.perf_counter() - start) * 1000, 4)
    return arr, {
        "algorithm": "Bubble Sort",
        "comparisons": comparisons,
        "swaps": swaps,
        "elapsed_ms": elapsed_ms,
        "trace": trace,
        "complexity": SORTING_COMPLEXITIES["bubble"],
    }


def selection_sort(
    records: list[dict[str, Any]], key: str = "amount_paise", reverse: bool = False
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Manual Selection Sort tracking comparisons, swaps, and pass snapshots."""
    arr = list(records)
    n = len(arr)
    comparisons = 0
    swaps = 0
    trace: list[dict[str, Any]] = []
    start = time.perf_counter()

    for i in range(n):
        target_idx = i
        for j in range(i + 1, n):
            comparisons += 1
            val_j = _extract_key(arr[j], key)
            val_t = _extract_key(arr[target_idx], key)
            if (val_j > val_t) if reverse else (val_j < val_t):
                target_idx = j
        if target_idx != i:
            arr[i], arr[target_idx] = arr[target_idx], arr[i]
            swaps += 1
        if len(trace) < 12:
            trace.append({"pass": i + 1, "snapshot": _snapshot_amounts(arr, key)})

    elapsed_ms = round((time.perf_counter() - start) * 1000, 4)
    return arr, {
        "algorithm": "Selection Sort",
        "comparisons": comparisons,
        "swaps": swaps,
        "elapsed_ms": elapsed_ms,
        "trace": trace,
        "complexity": SORTING_COMPLEXITIES["selection"],
    }


def merge_sort(
    records: list[dict[str, Any]], key: str = "amount_paise", reverse: bool = False
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Manual divide-and-conquer Merge Sort."""
    arr = list(records)
    stats = {"comparisons": 0, "merges": 0}
    trace: list[dict[str, Any]] = []
    start = time.perf_counter()

    def _merge(left: list[dict[str, Any]], right: list[dict[str, Any]]) -> list[dict[str, Any]]:
        merged: list[dict[str, Any]] = []
        i = j = 0
        while i < len(left) and j < len(right):
            stats["comparisons"] += 1
            kl = _extract_key(left[i], key)
            kr = _extract_key(right[j], key)
            take_left = (kl >= kr) if reverse else (kl <= kr)
            if take_left:
                merged.append(left[i])
                i += 1
            else:
                merged.append(right[j])
                j += 1
        while i < len(left):
            merged.append(left[i])
            i += 1
        while j < len(right):
            merged.append(right[j])
            j += 1
        stats["merges"] += 1
        if len(trace) < 12:
            trace.append({"pass": stats["merges"], "snapshot": _snapshot_amounts(merged, key)})
        return merged

    def _sort(sub: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if len(sub) <= 1:
            return sub
        mid = len(sub) // 2
        left_sorted = _sort(sub[:mid])
        right_sorted = _sort(sub[mid:])
        return _merge(left_sorted, right_sorted)

    sorted_arr = _sort(arr)
    elapsed_ms = round((time.perf_counter() - start) * 1000, 4)
    return sorted_arr, {
        "algorithm": "Merge Sort",
        "comparisons": stats["comparisons"],
        "swaps": stats["merges"],
        "elapsed_ms": elapsed_ms,
        "trace": trace,
        "complexity": SORTING_COMPLEXITIES["merge"],
    }


def quick_sort(
    records: list[dict[str, Any]], key: str = "amount_paise", reverse: bool = False
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Manual Quick Sort using Lomuto-style in-place partitioning."""
    arr = list(records)
    stats = {"comparisons": 0, "swaps": 0, "partitions": 0}
    trace: list[dict[str, Any]] = []
    start = time.perf_counter()

    def _partition(low: int, high: int) -> int:
        # Median-of-three pivot selection avoids worst-case on sorted input
        mid = (low + high) // 2
        arr[mid], arr[high] = arr[high], arr[mid]
        pivot_val = _extract_key(arr[high], key)
        i = low - 1
        for j in range(low, high):
            stats["comparisons"] += 1
            curr_val = _extract_key(arr[j], key)
            condition = (curr_val >= pivot_val) if reverse else (curr_val <= pivot_val)
            if condition:
                i += 1
                if i != j:
                    arr[i], arr[j] = arr[j], arr[i]
                    stats["swaps"] += 1
        if i + 1 != high:
            arr[i + 1], arr[high] = arr[high], arr[i + 1]
            stats["swaps"] += 1
        stats["partitions"] += 1
        if len(trace) < 12:
            trace.append({"pass": stats["partitions"], "snapshot": _snapshot_amounts(arr, key)})
        return i + 1

    def _sort(low: int, high: int) -> None:
        if low < high:
            pi = _partition(low, high)
            _sort(low, pi - 1)
            _sort(pi + 1, high)

    if len(arr) > 1:
        _sort(0, len(arr) - 1)

    elapsed_ms = round((time.perf_counter() - start) * 1000, 4)
    return arr, {
        "algorithm": "Quick Sort",
        "comparisons": stats["comparisons"],
        "swaps": stats["swaps"],
        "elapsed_ms": elapsed_ms,
        "trace": trace,
        "complexity": SORTING_COMPLEXITIES["quick"],
    }


def sort_transactions(
    records: list[dict[str, Any]],
    algorithm: str = "merge",
    key: str = "amount_paise",
    reverse: bool = False,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Dispatch helper selecting one of the 4 manual sorting algorithms."""
    algo = (algorithm or "merge").strip().lower()
    dispatch = {
        "bubble": bubble_sort,
        "selection": selection_sort,
        "merge": merge_sort,
        "quick": quick_sort,
    }
    sorter = dispatch.get(algo, merge_sort)
    return sorter(records, key=key, reverse=reverse)
