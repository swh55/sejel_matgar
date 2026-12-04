from __future__ import annotations

from fastapi.testclient import TestClient

from .conftest import create_store_payload, login
from server.app.utils.arabic_normalization import normalize_arabic


def test_normalize_arabic_examples():
    assert normalize_arabic("مُحَمَّد") == "محمد"
    assert normalize_arabic("شركة") == "شركه"
    assert normalize_arabic("عقارية") == "عقاريه"
    assert normalize_arabic("أإآٱ") == "اااا"
    assert normalize_arabic("١٢٣") == "123"
    assert normalize_arabic("  محمد   أحمد  ") == "محمد احمد"
    assert normalize_arabic("مـحـمـد") == "محمد"


def test_search_with_diacritics(client: TestClient):
    headers = login(client, "viewer")
    response = client.get("/api/stores", headers=headers, params={"owner": "مُحَمَّد"})
    assert response.status_code == 200
    assert response.json()["total"] >= 1
    assert response.json()["items"][0]["store_number"] == 1007


def test_search_taa_marbuta(client: TestClient):
    headers = login(client, "viewer")
    response = client.get("/api/stores", headers=headers, params={"investors": "شركه"})
    assert response.status_code == 200
    numbers = {x["store_number"] for x in response.json()["items"]}
    assert {1007, 912740}.issubset(numbers)


def test_search_fuzzy_typo(client: TestClient):
    headers = login(client, "viewer")
    response = client.get("/api/stores", headers=headers, params={"investors": "الفرن"})
    assert response.status_code == 200
    assert response.json()["total"] >= 1
    assert response.json()["items"][0]["store_number"] == 1007
    assert response.json()["fuzzy_used"] is True


def test_arabic_indic_store_number(client: TestClient):
    headers = login(client, "manager")
    response = client.post("/api/stores", headers=headers, json=create_store_payload(store_number="٢٠٠٥"))
    assert response.status_code == 200, response.text
    assert response.json()["store"]["store_number"] == 2005

    found = client.get("/api/stores", headers=headers, params={"store_number": "٢٠٠٥"})
    assert found.status_code == 200
    assert found.json()["total"] == 1
    assert found.json()["items"][0]["store_number"] == 2005


def test_search_flags(client: TestClient):
    headers = login(client, "viewer")
    seized = client.get("/api/stores", headers=headers, params={"flags": "seizure"})
    assert seized.status_code == 200
    assert {x["store_number"] for x in seized.json()["items"]} == {1007}

    none = client.get("/api/stores", headers=headers, params={"flags": "none"})
    assert none.status_code == 200
    assert 1009 in {x["store_number"] for x in none.json()["items"]}
