"""SerDesLab: a small playground for high-speed serial links."""

from .link import LinkConfig, LinkResult, effective_ffe_delay, simulate
from .metrics import LinkMetrics, evaluate_link, qfunc
from .sweep import SweepResult, sweep_link

__version__ = "0.2.0"

__all__ = [
    "LinkConfig",
    "LinkResult",
    "LinkMetrics",
    "SweepResult",
    "evaluate_link",
    "effective_ffe_delay",
    "qfunc",
    "simulate",
    "sweep_link",
    "__version__",
]
