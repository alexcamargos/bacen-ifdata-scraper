"""
Bacen IF.data AutoScraper & Data Manager

This script is designed to automate the download of reports from the Banco Central do Brasil's
IF.data tool. It facilitates the integration with automated data analysis and visualization tools,
ensuring easy and timely access to data.

Author: Alexsander Lopes Camargos
License: MIT
"""

from bacen_ifdata.data_transformer.schemas.foreign_exchange.quarterly_foreign_currency_flow import (
    ForeignExchangeQuarterlyForeignCurrencyFlowSchema,
)

__all__ = [
    'ForeignExchangeQuarterlyForeignCurrencyFlowSchema',
]
