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
    assert len(set(values)) == 4 and all(len(v) == 64 for v in values)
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


def test_old_env_moves_to_separate_storage_account(folder):
    # 서버가 저장소 관리자 계정을 쓰던 때의 .env (비밀번호는 이미 바꿈, MINIO_ROOT_* 는 없음)
    (folder / ".env").write_bytes(b"POSTGRES_PASSWORD=aaa\r\nS3_ACCESS_KEY=minioadmin\r\nS3_SECRET_KEY=bbb\r\nJWT_SECRET=ccc\r\n")

    changed = secure_env.secure(folder, lambda _: pytest.fail("DB 비밀번호는 그대로여야 한다"))

    text = (folder / ".env").read_text(encoding="utf-8")
    assert changed == ["MINIO_ROOT_PASSWORD", "S3_ACCESS_KEY"]
    assert secure_env.read_value(text, "S3_ACCESS_KEY") == "tennis-app"
    assert secure_env.read_value(text, "S3_SECRET_KEY") == "bbb"
    assert len(secure_env.read_value(text, "MINIO_ROOT_PASSWORD")) == 64
