from decimal import Decimal
from itertools import permutations

import pytest
from pydantic import ValidationError

from app.application.fixtures import load_fixtures
from app.domain.evaluation import evaluate
from app.domain.models import ExchangeRate, Offer, Sourced


@pytest.fixture
def scenario():
    return load_fixtures()


def changed(offer, **changes):
    payload = offer.model_dump()
    for name, value in changes.items():
        if value is None:
            payload[name] = None
        else:
            payload[name]["value"] = value
    return Offer.model_validate(payload)


def test_expected_business_case(scenario):
    evaluation = evaluate(scenario.offers, scenario.requirement, scenario.exchange_rates)
    results = {result.offer_id: result for result in evaluation.results}
    assert results["A"].technical_status == "eligible"
    assert results["B"].technical_status == "clarification_required"
    assert not results["B"].comparable
    assert results["C"].technical_status == "eligible"
    assert results["C"].normalized_price_usd == Decimal("187000.00")
    assert results["A2"].duplicate_of == "A"
    assert not results["A2"].comparable
    assert results["B"].missing_fields == ("warranty_months",)
    assert results["C"].missing_fields == ("warranty_months",)
    assert evaluation.ranking == ("A", "C")
    assert evaluation.recommended_offer_id == "A"
    assert evaluation.human_review_required
    a, _, _, c = scenario.offers
    assert a.delivery_days.value < c.delivery_days.value
    assert results["A"].normalized_price_usd < results["C"].normalized_price_usd


def test_deduplication_and_ranking_are_input_order_independent(scenario):
    expected = evaluate(scenario.offers, scenario.requirement, scenario.exchange_rates)
    for order in permutations(scenario.offers):
        assert evaluate(list(order), scenario.requirement, scenario.exchange_rates) == expected


@pytest.mark.parametrize("changes,status", [
    ({"power": "1199.99"}, "ineligible"),
    ({"power": "1200"}, "eligible"),
    ({"unit": "kVA"}, "clarification_required"),
    ({"rating": "PRP"}, "clarification_required"),
    ({"power": None}, "clarification_required"),
    ({"unit": None}, "clarification_required"),
    ({"rating": None}, "clarification_required"),
])
def test_technical_boundaries_and_no_inferred_equivalences(scenario, changes, status):
    offer = changed(scenario.offers[0], **changes)
    result = evaluate([offer], scenario.requirement, []).results[0]
    assert result.technical_status == status


def test_missing_exchange_rate_preserves_technical_eligibility(scenario):
    evaluation = evaluate([scenario.offers[-1]], scenario.requirement, [])
    assert evaluation.results[0].technical_status == "eligible"
    assert evaluation.results[0].normalized_price_usd is None
    assert not evaluation.results[0].comparable
    assert evaluation.recommended_offer_id is None


@pytest.mark.parametrize("field", ["price", "currency"])
def test_missing_commercial_data_excludes_comparison(scenario, field):
    evaluation = evaluate([changed(scenario.offers[0], **{field: None})], scenario.requirement, [])
    assert evaluation.results[0].technical_status == "eligible"
    assert not evaluation.results[0].comparable
    assert field in evaluation.results[0].missing_fields


def test_decimal_rounding_is_half_up(scenario):
    offer = changed(scenario.offers[-1], price="0.15")
    result = evaluate([offer], scenario.requirement, scenario.exchange_rates).results[0]
    assert result.normalized_price_usd == Decimal("0.17")
    assert result.model_dump(mode="json")["normalized_price_usd"] == "0.17"


def test_equal_price_tiebreak_uses_delivery_not_id(scenario):
    a = changed(scenario.offers[0], price="187000", delivery_days=40)
    c = scenario.offers[-1]
    assert evaluate([a, c], scenario.requirement, scenario.exchange_rates).ranking == ("C", "A")
    unknown = changed(a, delivery_days=None)
    assert evaluate([unknown, c], scenario.requirement, scenario.exchange_rates).ranking == ("C", "A")


def test_empty_evaluation_has_no_recommendation(scenario):
    result = evaluate([], scenario.requirement, [])
    assert result.ranking == ()
    assert result.recommended_offer_id is None


@pytest.mark.parametrize("value", [1.1, True, "NaN", "Infinity", "0", "-1", "1e100"])
def test_rejects_invalid_money(scenario, value):
    with pytest.raises(ValidationError):
        changed(scenario.offers[0], price=value)


@pytest.mark.parametrize("value", [1.1, True, "NaN", "Infinity", "0", "-1"])
def test_rejects_invalid_exchange_rate(scenario, value):
    with pytest.raises(ValidationError):
        ExchangeRate(currency="EUR", usd_per_unit=value, source=scenario.exchange_rates[0].source)


def test_ambiguous_ids_and_rates_are_rejected(scenario):
    with pytest.raises(ValueError, match="identificadores"):
        evaluate([scenario.offers[0], scenario.offers[0]], scenario.requirement, [])
    with pytest.raises(ValueError, match="tasa"):
        evaluate([], scenario.requirement, scenario.exchange_rates * 2)
    with pytest.raises(ValueError, match="USD"):
        evaluate([], scenario.requirement, [ExchangeRate(
            currency="USD", usd_per_unit="2", source=scenario.exchange_rates[0].source,
        )])


def test_all_present_values_have_literal_fixture_evidence(scenario):
    docs = {doc.id: doc for doc in scenario.documents}
    for offer in scenario.offers:
        for name in type(offer).model_fields:
            field = getattr(offer, name)
            if isinstance(field, Sourced):
                assert field.source.document_id == offer.document_id
                assert field.source.page == 1
                assert field.source.quote in docs[offer.document_id].content
                assert str(field.value) in field.source.quote
    assert docs["A.txt"].sha256 == docs["A2.txt"].sha256
    assert docs["A.txt"].id != docs["A2.txt"].id
    assert scenario.requirement.source.quote in docs["scenario.txt"].content


def test_reference_cannot_point_to_another_offer(scenario):
    data = scenario.offers[0].model_dump()
    data["price"]["source"]["document_id"] = "C.txt"
    with pytest.raises(ValidationError, match="fuente"):
        Offer.model_validate(data)
