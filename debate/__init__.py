"""Multi agent debate: two Claude debaters argue a motion, a third Claude judges."""

from .models import DebateConfig, Turn, Verdict, SideScore, DebateResult
from .engine import run_debate

__all__ = ["DebateConfig", "Turn", "Verdict", "SideScore", "DebateResult", "run_debate"]
__version__ = "0.1.0"
