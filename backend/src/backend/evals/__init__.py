"""Fixed task suite: how reliably do CopyCat's file executors do real work?

Run it with ``uv run python -m backend.evals``. It measures the execution layer
(deterministic, no API key needed): the model's choice of steps is a separate
question. Each task runs in a throwaway workspace and is checked on disk.
"""
