"""
Databricks Utilities Module

Provides helper utilities for Databricks notebooks including:
- Path handling for Git folders format
- Environment detection
- Configuration management
"""

from .path_helper import DatabricksPathHelper, create_path_helper

__all__ = ['DatabricksPathHelper', 'create_path_helper']
