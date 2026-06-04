"""Performance measurement helpers.

Wall-clock timing is portable; peak memory uses ``RUSAGE_CHILDREN`` which, on
Linux, captures the peak resident set of *waited-for child processes* — i.e. the
JVM subprocess that opendataloader-pdf shells out to. That is exactly the number
we care about for this engine, and it cannot be obtained any other way without
instrumenting the JVM.

Caveat: RUSAGE_CHILDREN is process-wide and cumulative, so concurrent
extractions in the same worker process can inflate the reading. The processor
serialises the measured section with a lock to keep it meaningful.
"""

from __future__ import annotations

import resource
import sys
import time
from dataclasses import dataclass


@dataclass
class Measurement:
    elapsed_ms: float
    peak_child_memory_mb: float | None


class Timer:
    """Context manager capturing elapsed time and child-process peak RSS delta."""

    def __init__(self) -> None:
        self._start: float = 0.0
        self._rss_before_kb: int = 0
        self.result: Measurement | None = None

    def __enter__(self) -> "Timer":
        self._rss_before_kb = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
        self._start = time.perf_counter()
        return self

    def __exit__(self, *_exc: object) -> None:
        elapsed_ms = (time.perf_counter() - self._start) * 1000.0
        rss_after_kb = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss

        # ru_maxrss units: kilobytes on Linux, bytes on macOS.
        divisor = 1024.0 * 1024.0 if sys.platform == "darwin" else 1024.0
        peak_mb: float | None = None
        if rss_after_kb >= self._rss_before_kb:
            # ru_maxrss is a high-water mark, not a live gauge; the post-run peak
            # is the best available proxy for this extraction's JVM footprint.
            peak_mb = round(rss_after_kb / divisor, 1)

        self.result = Measurement(
            elapsed_ms=round(elapsed_ms, 1),
            peak_child_memory_mb=peak_mb,
        )
