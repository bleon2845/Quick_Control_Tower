"""La recta vive en qct.shared. Finance y Transport usan la misma función."""

from qct.shared.trend import closed_month_trend, project_trend

__all__ = ["closed_month_trend", "project_trend"]
