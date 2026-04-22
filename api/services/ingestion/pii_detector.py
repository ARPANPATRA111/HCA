"""
PII Detector — detect and optionally redact PHI/PII using Presidio.
Supports HIPAA-relevant entity types.
"""

from __future__ import annotations

import importlib.util
from typing import Any, Dict, List, Optional

from loguru import logger

try:
    from presidio_analyzer import AnalyzerEngine, RecognizerResult
    from presidio_anonymizer import AnonymizerEngine
    from presidio_anonymizer.entities import OperatorConfig

    _HAS_PRESIDIO = True
except ImportError:
    _HAS_PRESIDIO = False
    logger.warning("Presidio not installed — PII detection disabled")


HEALTHCARE_ENTITIES = [
    "PERSON",
    "PHONE_NUMBER",
    "EMAIL_ADDRESS",
    "US_SSN",
    "US_DRIVER_LICENSE",
    "CREDIT_CARD",
    "DATE_TIME",
    "LOCATION",
    "NRP",
    "MEDICAL_LICENSE",
    "IP_ADDRESS",
]


class PIIDetector:
    def __init__(self, redaction_mode: str = "mask"):
        """
        redaction_mode: 'mask' | 'redact' | 'hash' | 'none'
        """
        self.redaction_mode = redaction_mode
        self._analyzer: Optional[Any] = None
        self._anonymizer: Optional[Any] = None

        if _HAS_PRESIDIO and redaction_mode != "none":
            # Presidio's default NLP engine may attempt large runtime downloads (e.g., spaCy lg model).
            # For container reliability, only enable Presidio when a local spaCy English model is present.
            has_spacy_model = bool(
                importlib.util.find_spec("en_core_web_lg") or importlib.util.find_spec("en_core_web_sm")
            )
            if not has_spacy_model:
                logger.warning("No local spaCy English model found; PII detection disabled for this run")
                return
            try:
                self._analyzer = AnalyzerEngine()
                self._anonymizer = AnonymizerEngine()
            except Exception as exc:
                logger.warning(f"Failed to initialize Presidio analyzer; PII detection disabled: {exc}")

    def detect(self, text: str) -> List[Dict[str, Any]]:
        """Detect PII entities in text."""
        if not self._analyzer:
            return []

        results: List[RecognizerResult] = self._analyzer.analyze(
            text=text,
            language="en",
            entities=HEALTHCARE_ENTITIES,
        )
        return [
            {
                "entity_type": r.entity_type,
                "start": r.start,
                "end": r.end,
                "score": round(r.score, 3),
                "text_snippet": text[r.start:r.end][:3] + "***",
            }
            for r in results
        ]

    def redact(self, text: str) -> tuple[str, List[Dict[str, Any]]]:
        """Detect and redact PII. Returns (redacted_text, detections)."""
        if not self._analyzer or self.redaction_mode == "none":
            return text, []

        results = self._analyzer.analyze(
            text=text,
            language="en",
            entities=HEALTHCARE_ENTITIES,
        )

        if not results:
            return text, []

        detections = [
            {"entity_type": r.entity_type, "start": r.start, "end": r.end, "score": round(r.score, 3)}
            for r in results
        ]

        if self.redaction_mode == "mask":
            operators = {r.entity_type: OperatorConfig("mask", {"chars_to_mask": 4, "masking_char": "*", "from_end": False}) for r in results}
        elif self.redaction_mode == "hash":
            operators = {r.entity_type: OperatorConfig("hash", {"hash_type": "sha256"}) for r in results}
        else:
            operators = {r.entity_type: OperatorConfig("replace", {"new_value": f"<{r.entity_type}>"}) for r in results}

        anonymized = self._anonymizer.anonymize(text=text, analyzer_results=results, operators=operators)
        return anonymized.text, detections

    def summarize_detections(self, detections: List[Dict[str, Any]]) -> Dict[str, int]:
        """Summarize PII detections by entity type."""
        summary: Dict[str, int] = {}
        for d in detections:
            et = d["entity_type"]
            summary[et] = summary.get(et, 0) + 1
        return summary
