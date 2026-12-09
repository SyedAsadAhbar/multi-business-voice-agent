"""Knowledge base tests: questions find the right FAQ, and off-topic ones find nothing."""

import knowledge_base

PEST = "knowledge/pest-control"
DENTAL = "knowledge/dental-clinic"
MIN = 0.34


def first_answer(path, query):
    results = knowledge_base.search(path, query, MIN)
    return results[0].question if results else None


def test_pest_safety_question():
    assert "safe" in first_answer(PEST, "is it safe for my dog").lower()


def test_dental_parking_question():
    assert "parking" in first_answer(DENTAL, "where do I park").lower()


def test_dental_cancellation_question():
    assert "cancel" in first_answer(DENTAL, "how do I cancel my appointment").lower()


def test_businesses_dont_share_answers():
    # The pest control FAQ knows nothing about insurance plans or x-rays.
    assert first_answer(PEST, "x-ray cleaning") is None


def test_off_topic_returns_nothing():
    assert first_answer(DENTAL, "who won the football game") is None
