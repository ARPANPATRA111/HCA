"""Unit tests for document-grounded suggested questions."""

from api.services.ingestion.question_suggester import suggest_questions


def test_suggestions_are_grounded_in_visible_document_topics():
    chunks = [
        {
            "text": (
                "HIPAA Access Control Policy\n\n"
                "Document Purpose\n"
                "This policy defines minimum safeguards for protecting electronic protected health information.\n\n"
                "Administrative Safeguards\n"
                "The compliance officer must review user access rights at least once every quarter.\n\n"
                "Technical Safeguards\n"
                "Encryption must be enabled for ePHI at rest and in transit.\n\n"
                "Incident Handling\n"
                "Any suspected unauthorized disclosure of ePHI must be escalated to the security lead within 24 hours."
            ),
            "section_title": None,
        }
    ]

    questions = suggest_questions("HIPAA_Access_Control_Policy.txt", "HIPAA", chunks, limit=5)

    assert "What does HIPAA Access Control Policy say about Administrative Safeguards?" in questions
    assert "What does HIPAA Access Control Policy say about Technical Safeguards?" in questions
    assert "What does HIPAA Access Control Policy say about Incident Handling?" in questions
    assert "What incident or breach response steps are described in HIPAA Access Control Policy?" not in questions


def test_returns_no_generic_questions_when_document_has_no_grounded_topics():
    questions = suggest_questions("misc.txt", "OTHER", [{"text": "", "section_title": None}], limit=4)
    assert questions == []


def test_short_safeguard_documents_still_get_grounded_question():
    questions = suggest_questions(
        "probe.txt",
        "HIPAA",
        [{"text": "HIPAA requires safeguards for ePHI at rest and in transit.", "section_title": None}],
        limit=4,
    )

    assert "What does probe say about ePHI safeguards?" in questions