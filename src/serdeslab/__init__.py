"""SerDesLab: a small playground for high-speed serial links."""

from .design import (
    DEFAULT_CTLE_VALUES,
    DEFAULT_FFE_TAPS,
    DesignPoint,
    DesignResult,
    design_link,
)
from .link import (
    LinkConfig,
    LinkResult,
    effective_ffe_delay,
    effective_tx_ffe_delay,
    simulate,
)
from .metrics import LinkMetrics, evaluate_link, qfunc
from .sweep import SweepResult, sweep_link

__version__ = "0.4.0"

__all__ = [
    "DEFAULT_CTLE_VALUES",
    "DEFAULT_FFE_TAPS",
    "DesignPoint",
    "DesignResult",
    "LinkConfig",
    "LinkResult",
    "LinkMetrics",
    "SweepResult",
    "design_link",
    "evaluate_link",
    "effective_ffe_delay",
    "effective_tx_ffe_delay",
    "qfunc",
    "simulate",
    "sweep_link",
    "__version__",
]
