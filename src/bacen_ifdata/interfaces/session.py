"""
Session Protocol for Bacen IF.data

This module defines the interface for session management, enabling
dependency inversion and facilitating testing with mocks.
"""

from pathlib import Path
from typing import Protocol

from bacen_ifdata.scraper.catalog import HistoricalReport


# pylint: disable=too-few-public-methods
class SessionProtocol(Protocol):
    """Protocol defining the interface for session management.

    This protocol specifies the methods that any Session implementation
    must provide for managing web sessions with the IF.data tool.
    """

    def open(self) -> None:
        """Opens the session by initializing the browser."""

    def cleanup(self) -> None:
        """Cleans up the session and releases resources."""

    def get_data_bases(self) -> list[str]:
        """Returns a list of available data bases.

        Returns:
            A list of available data bases.
        """

    def download_reports(
        self,
        data_base: str,
        institution_type: str,
        report_type: str,
    ) -> Path:
        """Downloads reports from the IF.data tool.

        Args:
            data_base: The base date for the reports to be downloaded.
            institution_type: The institution type for the reports to be downloaded.
            report_type: The report type to be downloaded.

        Returns:
            Path to the completed original CSV.

        Raises:
            TimeoutError: The browser did not finish downloading the CSV.
        """

    def export_historical_report(
        self,
        target: HistoricalReport,
        *,
        fresh: bool = False,
    ) -> bytes:
        """Export a complete CSV from the historical report catalog.

        Args:
            target: Catalog selection to export.
            fresh: Reload the source before retrying the export.
        Returns:
            The original CSV bytes.
        Raises:
            IfDataScraperException: The portal could not export the selection.
        """
