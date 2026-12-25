"""촬영 조건 검사 API (MediaPipe 대신 합성 관절)."""

import cv2
import numpy as np

from analysis import setup_checker
from analysis.tests.test_setup_checker import person


def jpeg(h=1000, w=600) -> bytes:
    ok, buf = cv2.imencode(".jpg", np.zeros((h, w, 3), np.uint8))
    return buf.tobytes()


def test_setup_check_ok(client, auth, monkeypatch):
    monkeypatch.setattr(setup_checker, "landmarks_from_image", lambda img: person() * [0.64, 0.64, 1, 1])
    r = client.post("/api/v1/setup-check", headers=auth, files={"image": ("f.jpg", jpeg(), "image/jpeg")})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["ok"] and body["person"]
    assert body["image_size"] == [384, 640]  # 긴 변 640 으로 줄임
    assert len(body["landmarks"]) == 33


def test_setup_check_no_person(client, auth, monkeypatch):
    monkeypatch.setattr(setup_checker, "landmarks_from_image", lambda img: None)
    r = client.post("/api/v1/setup-check", headers=auth, files={"image": ("f.jpg", jpeg(), "image/jpeg")})
    assert r.status_code == 200
    assert r.json()["ok"] is False and r.json()["landmarks"] is None


def test_setup_check_bad_image_and_login(client, auth):
    for bad in (b"nope", b""):
        r = client.post("/api/v1/setup-check", headers=auth, files={"image": ("f.jpg", bad, "image/jpeg")})
        assert r.status_code == 400
    r = client.post("/api/v1/setup-check", files={"image": ("f.jpg", jpeg(), "image/jpeg")})
    assert r.status_code == 401
