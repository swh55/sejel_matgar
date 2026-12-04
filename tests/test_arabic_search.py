from __future__ import annotations

from common.arabic import normalize_arabic

from .conftest import create_store_payload, login


def test_normalize_arabic_examples():
    assert normalize_arabic("مُحَمَّد") == "محمد"
    assert normalize_arabic("شركة") == "شركه"
    assert normalize_arabic("عقارية") == "عقاريه"
    assert normalize_arabic("أإآٱ") == "اااا"
    assert normalize_arabic("١٢٣") == "123"
    assert normalize_arabic("  محمد   أحمد  ") == "محمد احمد"
    assert normalize_arabic("مـحـمـد") == "محمد"


def test_search_with_diacritics(svc):
    login(svc, "viewer")
    result = svc.search_stores({"owner": "مُحَمَّد"})
    assert result["total"] >= 1
    assert result["items"][0]["store_number"] == 1007


def test_search_taa_marbuta(svc):
    login(svc, "viewer")
    result = svc.search_stores({"investors": "شركه"})
    numbers = {x["store_number"] for x in result["items"]}
    assert {1007, 912740}.issubset(numbers)


def test_search_fuzzy_typo(svc):
    login(svc, "viewer")
    result = svc.search_stores({"investors": "الفرن"})
    assert result["total"] >= 1
    assert result["items"][0]["store_number"] == 1007
    assert result["fuzzy_used"] is True


def test_arabic_indic_store_number(svc):
    login(svc, "manager")
    created = svc.create_store(create_store_payload(store_number="٢٠٠٥"))
    assert created["store"]["store_number"] == 2005

    found = svc.search_stores({"store_number": "٢٠٠٥"})
    assert found["total"] == 1
    assert found["items"][0]["store_number"] == 2005


def test_search_flags(svc):
    login(svc, "viewer")
    seized = svc.search_stores({"flags": "seizure"})
    assert {x["store_number"] for x in seized["items"]} == {1007}

    none = svc.search_stores({"flags": "none"})
    assert 1009 in {x["store_number"] for x in none["items"]}
