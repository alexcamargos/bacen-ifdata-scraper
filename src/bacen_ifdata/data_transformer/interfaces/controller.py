"""Bacen IF.data AutoScraper & Data Manager"""

from pathlib import Path
from typing import Protocol

import pandas as pd

from bacen_ifdata.data_transformer.schemas.interfaces import SchemaProtocol
from bacen_ifdata.scraper.institutions import InstitutionType as Institutions


# pylint: disable=too-few-public-methods
class TransformerControllerInterface(Protocol):
    """Represents the interface for the Transformer Controller."""

    def transform(self, file_path: Path, schema: SchemaProtocol, institution: Institutions) -> pd.DataFrame:
        """Transforms the data from the given file path according to the specified schema.

        Args:
            file_path (Path): The path to the file to be transformed.
            schema (SchemaProtocol): The schema to be used for transformation.
            institution (Institutions): The institution type.

        Returns:
            pd.DataFrame: The transformed DataFrame.
        """
