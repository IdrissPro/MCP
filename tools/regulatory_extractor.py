"""

Provides utilities to parse, summarize, and extract structured information
from synthetic or open-source regulatory documents. This module is used by
the MCP regulatory-extractor tool to allow bank AI agents to query
specific regulatory obligations.

This module does NOT use any proprietary regulation databases.
It works on open text and simulated regulatory excerpts.
"""

import re
from typing import Dict, List, Any


class RegulatoryExtractor:
    """
    A simple text-based regulatory extractor based on pattern matching
    and sentence scoring. This is NOT an NLP-heavy module by design
    so it can be updated later with near-production NLP pipelines.

    Supported extractions:
        - capital requirements
        - liquidity ratios
        - reporting obligations
        - definitions and key terms
        - detection of section boundaries
    """

    # Simple keyword dictionaries — these can be expanded easily
    CAPITAL_KEYWORDS = ["capital requirement", "tier 1", "tier 2", "CET1", "risk-weight", "RWA"]
    LIQUIDITY_KEYWORDS = ["LCR", "liquidity coverage", "NSFR", "stable funding"]
    REPORTING_KEYWORDS = ["report", "must disclose", "submission", "filing", "template"]
    DEFINITION_PATTERNS = [
        r"Definition of ([A-Za-z0-9\- ]+):",
        r"([A-Za-z0-9\- ]+) is defined as",
        r"means ([A-Za-z0-9\- ]+)"
    ]

    def __init__(self, text: str):
        """
        Initialize the extractor with raw regulatory text.
        """
        self.text = text
        self.sentences = self._split_sentences(text)

    # ------------------------------------------------------------
    # Utility functions
    # ------------------------------------------------------------

    def _split_sentences(self, text: str) -> List[str]:
        """Very simple sentence segmentation."""
        return [s.strip() for s in re.split(r"[.!?]\s+", text) if s.strip()]

    def _search_sentences(self, keywords: List[str]) -> List[str]:
        """Find sentences that contain any keyword."""
        results = []
        for sent in self.sentences:
            for kw in keywords:
                if kw.lower() in sent.lower():
                    results.append(sent)
                    break
        return results

    # ------------------------------------------------------------
    # Extraction functions
    # ------------------------------------------------------------

    def extract_capital_requirements(self) -> List[str]:
        """Extract sentences related to capital requirements."""
        return self._search_sentences(self.CAPITAL_KEYWORDS)

    def extract_liquidity_ratios(self) -> List[str]:
        """Extract sentences related to liquidity ratios."""
        return self._search_sentences(self.LIQUIDITY_KEYWORDS)

    def extract_reporting_obligations(self) -> List[str]:
        """Extract sentences involving mandatory reporting."""
        return self._search_sentences(self.REPORTING_KEYWORDS)

    def extract_definitions(self) -> Dict[str, str]:
        """
        Extract definitions using regex patterns.
        Output: { term: definition_sentence }
        """
        definitions = {}

        for sent in self.sentences:
            for pattern in self.DEFINITION_PATTERNS:
                match = re.search(pattern, sent, flags=re.IGNORECASE)
                if match:
                    term = match.group(1).strip()
                    definitions[term] = sent
        return definitions

    # ------------------------------------------------------------
    # High-level combined extractor
    # ------------------------------------------------------------

    def extract_all(self) -> Dict[str, Any]:
        """
        Extract all supported regulatory items.

        Returns
        -------
        Dict[str, Any]
            {
                "capital_requirements": [...],
                "liquidity_ratios": [...],
                "reporting_obligations": [...],
                "definitions": { ... }
            }
        """
        return {
            "capital_requirements": self.extract_capital_requirements(),
            "liquidity_ratios": self.extract_liquidity_ratios(),
            "reporting_obligations": self.extract_reporting_obligations(),
            "definitions": self.extract_definitions(),
        }
