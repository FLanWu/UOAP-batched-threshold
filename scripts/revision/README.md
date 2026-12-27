# Revision experiment scripts

- `m_sweep.py`: pattern-length sweep (m=64/128/256/512, 10 seeds).
- `extract_trace_and_stats.py`, `summarize_trace.py`: batch-threshold traces and query-level statistics.
- `thread_numa.py`: 8/16/32-thread and dual-socket placement experiment.
- `active_words.py`: Edlib active 64-bit word instrumentation (patched source snapshot in `results/revision/active_words/source/`).
- `non_divisible.py`: large-scale run at n=99,700,000 with clipped final blocks.
- `verify_revision.py`: consistency checks for revision artifacts.

Note: scripts contain absolute server paths from the experiment host and should be adjusted for another installation.
