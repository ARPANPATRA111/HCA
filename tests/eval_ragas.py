"""
RAGAS-style evaluation harness for the Agentic RAG pipeline.
Evaluates: Faithfulness, Answer Relevancy, Context Precision, Context Recall.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class EvalSample:
    """A single evaluation sample."""
    question: str
    ground_truth: str
    answer: str = ""
    contexts: List[str] = field(default_factory=list)
    confidence_score: float = 0.0
    citations: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class EvalMetrics:
    """Aggregated evaluation metrics."""
    faithfulness: float = 0.0
    answer_relevancy: float = 0.0
    context_precision: float = 0.0
    context_recall: float = 0.0
    avg_confidence: float = 0.0
    total_samples: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "faithfulness": round(self.faithfulness, 4),
            "answer_relevancy": round(self.answer_relevancy, 4),
            "context_precision": round(self.context_precision, 4),
            "context_recall": round(self.context_recall, 4),
            "avg_confidence": round(self.avg_confidence, 4),
            "total_samples": self.total_samples,
        }


def compute_faithfulness(answer: str, contexts: List[str]) -> float:
    """
    Heuristic faithfulness: fraction of answer sentences
    that have lexical overlap with at least one context chunk.
    """
    if not answer or not contexts:
        return 0.0

    import re
    sentences = [s.strip() for s in re.split(r'[.!?]+', answer) if s.strip()]
    if not sentences:
        return 0.0

    context_text = " ".join(contexts).lower()
    context_words = set(context_text.split())

    supported = 0
    for sent in sentences:
        sent_words = set(sent.lower().split())
        overlap = len(sent_words & context_words)
        if overlap / max(len(sent_words), 1) > 0.3:
            supported += 1

    return supported / len(sentences)


def compute_answer_relevancy(question: str, answer: str) -> float:
    """
    Heuristic relevancy: keyword overlap between question and answer.
    """
    if not question or not answer:
        return 0.0

    q_words = set(question.lower().split())
    a_words = set(answer.lower().split())

    # Remove stop words
    stop_words = {"the", "a", "an", "is", "are", "was", "were", "what", "how", "which", "for", "in", "of", "to", "and", "or"}
    q_keywords = q_words - stop_words
    a_keywords = a_words - stop_words

    if not q_keywords:
        return 0.5

    overlap = len(q_keywords & a_keywords)
    return min(overlap / len(q_keywords), 1.0)


def compute_context_precision(contexts: List[str], ground_truth: str) -> float:
    """
    Fraction of retrieved contexts that are relevant to ground truth.
    """
    if not contexts or not ground_truth:
        return 0.0

    gt_words = set(ground_truth.lower().split())
    relevant = 0

    for ctx in contexts:
        ctx_words = set(ctx.lower().split())
        overlap = len(gt_words & ctx_words)
        if overlap / max(len(gt_words), 1) > 0.1:
            relevant += 1

    return relevant / len(contexts)


def compute_context_recall(contexts: List[str], ground_truth: str) -> float:
    """
    Fraction of ground truth information covered by retrieved contexts.
    """
    if not contexts or not ground_truth:
        return 0.0

    import re
    gt_sentences = [s.strip() for s in re.split(r'[.!?]+', ground_truth) if s.strip()]
    if not gt_sentences:
        return 0.0

    context_text = " ".join(contexts).lower()
    context_words = set(context_text.split())

    recalled = 0
    for sent in gt_sentences:
        sent_words = set(sent.lower().split())
        overlap = len(sent_words & context_words)
        if overlap / max(len(sent_words), 1) > 0.3:
            recalled += 1

    return recalled / len(gt_sentences)


def evaluate_pipeline(samples: List[EvalSample]) -> EvalMetrics:
    """Run full evaluation over a set of samples."""
    if not samples:
        return EvalMetrics()

    total_faith = 0.0
    total_relevancy = 0.0
    total_precision = 0.0
    total_recall = 0.0
    total_confidence = 0.0

    for s in samples:
        total_faith += compute_faithfulness(s.answer, s.contexts)
        total_relevancy += compute_answer_relevancy(s.question, s.answer)
        total_precision += compute_context_precision(s.contexts, s.ground_truth)
        total_recall += compute_context_recall(s.contexts, s.ground_truth)
        total_confidence += s.confidence_score

    n = len(samples)
    return EvalMetrics(
        faithfulness=total_faith / n,
        answer_relevancy=total_relevancy / n,
        context_precision=total_precision / n,
        context_recall=total_recall / n,
        avg_confidence=total_confidence / n,
        total_samples=n,
    )


# ── Sample Evaluation Dataset ────────────────────────────────────────────

HEALTHCARE_EVAL_DATASET: List[Dict[str, str]] = [
    {
        "question": "What are the HIPAA requirements for encrypting patient data at rest?",
        "ground_truth": "HIPAA requires covered entities to implement encryption as an addressable specification under the Security Rule. Data at rest must use AES-256 or equivalent encryption. Organizations must document risk analysis if choosing not to encrypt.",
    },
    {
        "question": "What are the breach notification requirements under HIPAA?",
        "ground_truth": "HIPAA requires notification to affected individuals within 60 days of breach discovery. Breaches affecting 500+ individuals must be reported to HHS and media. Smaller breaches are logged and reported annually.",
    },
    {
        "question": "What PHI identifiers must be removed for de-identification under Safe Harbor?",
        "ground_truth": "Safe Harbor requires removal of 18 identifiers: names, geographic data smaller than state, dates, phone numbers, fax numbers, email addresses, SSN, medical record numbers, health plan beneficiary numbers, account numbers, certificate/license numbers, vehicle identifiers, device identifiers, URLs, IP addresses, biometric identifiers, full-face photos, and any other unique identifying number.",
    },
    {
        "question": "What is the minimum necessary standard in HIPAA?",
        "ground_truth": "The minimum necessary standard requires covered entities to limit PHI access and disclosure to the minimum amount necessary to accomplish the intended purpose. This applies to uses, disclosures, and requests for PHI.",
    },
    {
        "question": "What are SOC 2 Trust Service Criteria?",
        "ground_truth": "SOC 2 is based on five Trust Service Criteria: Security (mandatory), Availability, Processing Integrity, Confidentiality, and Privacy. Organizations select applicable criteria based on their services and commitments.",
    },
]


if __name__ == "__main__":
    # Demo with synthetic data
    samples = []
    for item in HEALTHCARE_EVAL_DATASET:
        sample = EvalSample(
            question=item["question"],
            ground_truth=item["ground_truth"],
            answer=item["ground_truth"],  # Perfect answer for demo
            contexts=[item["ground_truth"]],
            confidence_score=0.95,
        )
        samples.append(sample)

    metrics = evaluate_pipeline(samples)
    print(json.dumps(metrics.to_dict(), indent=2))
