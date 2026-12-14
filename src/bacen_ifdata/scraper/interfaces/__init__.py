"""Scraper interfaces module for Bacen IF.data."""

from bacen_ifdata.scraper.interfaces.browser import BrowserProtocol
from bacen_ifdata.scraper.interfaces.interacting import Browser

__all__ = ['Browser', 'BrowserProtocol']
