from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.db import Database  # noqa: E402
from common.seed import seed_demo  # noqa: E402
from common.service import Service  # noqa: E402

DEMO_PASSWORDS = {
    "manager": "Manager@123",
    "supervisor": "Supervisor@123",
    "entry": "Entry@123",
    "viewer": "Viewer@123",
}


@pytest.fixture()
def svc(tmp_path):
    db = Database(tmp_path / "test.db")
    db.open(create=True)
    seed_demo(db)
    service = Service(db, "اختبار")
    yield service
    db.close()


def login(service: Service, username: str, password: str | None = None) -> dict:
    return service.login(username, password or DEMO_PASSWORDS[username])


def create_store_payload(**overrides) -> dict:
    data = {
        "store_number": "2001",
        "address": "حلب - الشهباء - شارع تشرين - بناء السلام - محل 1",
        "real_estate_area": "الشهباء",
        "minutes_number": "9001",
        "subdivision_number": "4",
        "plot": "55",
        "shop_number": "1",
        "doors": "1",
        "building": "السلام",
        "neighborhood": "الشهباء",
        "street": "تشرين",
        "owner": "عمرو Test السالم",
        "investors": "شركة النور",
        "commercial_register_number": "77001",
        "store_type": "متجر نهائي",
        "governorate": "حلب",
    }
    data.update(overrides)
    return data
