"""
Bacen IF.data AutoScraper & Data Manager

This script is designed to automate the download of reports from the Banco Central do Brasil's
IF.data tool. It facilitates the integration with automated data analysis and visualization tools,
ensuring easy and timely access to data.

Author: Alexsander Lopes Camargos
License: MIT
"""

import pandas as pd

from bacen_ifdata.data_transformer.transformers.base import BaseTransformer


# pylint: disable=too-few-public-methods
class PrudentialConglomeratesTransformer(BaseTransformer):
    """Converts raw input data into well-organized, structured information
    tailored for prudential conglomerates.
    """

    def apply_business_rules(self, data_frame: pd.DataFrame) -> pd.DataFrame:
        """Applies specific business rules to the DataFrame.

        Args:
            data_frame (pd.DataFrame): The DataFrame to be processed.

        Returns:
            pd.DataFrame: The processed DataFrame.
        """

        # Capitalizes the city name
        if 'cidade' in data_frame.columns:
            data_frame['cidade'] = data_frame['cidade'].str.title()

        # Normalize 'consolidado_bancario' to lowercase to match seeds
        if 'consolidado_bancario' in data_frame.columns:
            data_frame['consolidado_bancario'] = data_frame['consolidado_bancario'].str.lower()

        # Ensure 'segmento_resolucao' is categorical or string, but do NOT fillna with "Não informado"
        # because the seed only contains s1-s5. Nulls are better for RI.
        if 'segmento_resolucao' in data_frame.columns:
            data_frame['segmento_resolucao'] = data_frame['segmento_resolucao'].astype('object')

        return data_frame
