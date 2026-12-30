"""SerDesLab: a small playground for high-speed serial links."""

from .link import LinkConfig, LinkResult, effective_ffe_delay, simulate
from .metrics import LinkMetrics, evaluate_link, qfunc

__version__ = "0.1.0"

__all__ = [
    "LinkConfig",
    "LinkResult",
    "LinkMetrics",
    "evaluate_link",
    "effective_ffe_delay",
    "qfunc",
    "simulate",
    "__version__",
]
