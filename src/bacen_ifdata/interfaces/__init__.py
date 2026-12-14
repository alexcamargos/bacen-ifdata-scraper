"""Interfaces module for Bacen IF.data."""

from bacen_ifdata.interfaces.pipeline_manager import PipelineManagerProtocol
from bacen_ifdata.interfaces.session import SessionProtocol

__all__ = ['PipelineManagerProtocol', 'SessionProtocol']
