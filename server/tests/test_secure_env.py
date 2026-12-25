"""비밀번호 교체 스크립트 (server/scripts/secure_env.py)."""

import importlib.util
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("secure_env", ROOT / "server/scripts/secure_env.py")
secure_env = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(secure_env)

EXAMPLE = (ROOT / ".env.example").read_text(encoding="utf-8")


@pytest.fixture
def folder(tmp_path):
    (tmp_path / ".env.example").write_bytes(EXAMPLE.encode("utf-8"))
    return tmp_path


def test_replaces_example_values_and_keeps_the_rest(folder):
    # 윈도우 줄바꿈(CRLF)과 사용자가 바꾼 다른 값은 그대로 남아야 한다
    old = EXAMPLE.replace("S3_BUCKET=tennis-videos", "S3_BUCKET=mine").replace("\n", "\r\n")
    (folder / ".env").write_bytes(old.encode("utf-8"))
    db_calls = []

    changed = secure_env.secure(folder, db_calls.append)

    text = (folder / ".env").read_bytes().decode("utf-8")
    assert changed == list(secure_env.SECRET_KEYS)
    values = [secure_env.read_value(text, k) for k in secure_env.SECRET_KEYS]
    assert len(set(values)) == 3 and all(len(v) == 64 for v in values)
    assert f":{values[0]}@localhost" in secure_env.read_value(text, "DATABASE_URL")
    assert secure_env.read_value(text, "S3_BUCKET") == "mine"
    assert text.count("\n") == text.count("\r\n") == old.count("\r\n")
    assert db_calls == [text]


def test_second_run_changes_nothing(folder):
    secure_env.secure(folder, lambda _: None)  # .env 가 없으면 만든다
    before = (folder / ".env").read_bytes()
    assert secure_env.secure(folder, lambda _: pytest.fail("DB 를 또 바꿈")) == []
    assert (folder / ".env").read_bytes() == before


def test_db_failure_keeps_env(folder):
    (folder / ".env").write_bytes(EXAMPLE.encode("utf-8"))

    def fail(_):
        raise subprocess.CalledProcessError(1, "docker")

    with pytest.raises(subprocess.CalledProcessError):
        secure_env.secure(folder, fail)
    assert (folder / ".env").read_bytes() == EXAMPLE.encode("utf-8")
    assert not (folder / ".env.new").exists()
