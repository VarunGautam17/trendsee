"""Performance profiling for the visual analysis pipeline.

Usage::

    python scripts/profile_pipeline.py

Outputs ``data/logs/profile_pipeline.stats`` which can be inspected with::

    python -m pstats data/logs/profile_pipeline.stats
"""

from __future__ import annotations

import cProfile
import pstats
import sys
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src.ingestion.capture_adapter import SyntheticGenerator
from src.analysis.pipeline import AnalysisPipeline

_SAMPLES = 20


def main() -> None:
    gen = SyntheticGenerator()
    pipeline = AnalysisPipeline()

    print(f"Profiling {_SAMPLES} pipeline runs...")
    profiler = cProfile.Profile()
    profiler.enable()

    for i in range(_SAMPLES):
        img_path, meta = gen.generate_chart(sequence_id=i)
        pipeline.run(img_path, meta)

    profiler.disable()

    stats_path = Path("data/logs/profile_pipeline.stats")
    stats_path.parent.mkdir(parents=True, exist_ok=True)
    profiler.dump_stats(str(stats_path))

    print(f"Stats saved to {stats_path}")
    print("\nTop 20 by cumulative time:")
    stats = pstats.Stats(str(stats_path))
    stats.sort_stats("cumulative").print_stats(20)

    # Quick check: average tick should be < 30s
    total_time = stats.total_tt
    avg = total_time / _SAMPLES
    print(f"\nAverage pipeline runtime: {avg:.3f}s (threshold: 30s)")
    if avg > 30:
        print("WARNING: Average tick exceeds 30s. Consider downscaling image resolution.")
    else:
        print("OK: Average tick within acceptable range.")


if __name__ == "__main__":
    main()
