""".env 에 남아 있는 예시 비밀번호를 무작위 값으로 바꾸는 스크립트 (표준 라이브러리만 씀).

사용법 (저장소 폴더에서, Docker Desktop 을 켠 뒤):
  python server/scripts/secure_env.py
  docker compose up -d

.env.example 과 값이 같거나 비어 있는 비밀번호만 바꾼다. 서버가 저장소 관리자 계정을 쓰던
예전 .env 는 앱 전용 계정을 쓰게 고친다. 이미 바꾼 값은 건드리지 않으니 여러 번 실행해도 된다.
DB 비밀번호는 .env 만 고치면 이미 만들어진 DB 와 어긋나므로, DB 안의 비밀번호도 같이 바꾼다.
새 값은 화면에 찍지 않는다.
"""

from __future__ import annotations

import os
import re
import secrets
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SECRET_KEYS = ("POSTGRES_PASSWORD", "S3_SECRET_KEY", "JWT_SECRET", "MINIO_ROOT_PASSWORD")
OLD_ACCESS_KEY = "minioadmin"  # 예전 .env 는 서버도 저장소 관리자 계정을 썼다


def read_value(text: str, key: str) -> str | None:
    m = re.search(rf"^{key}=([^\r\n]*)", text, re.M)
    return m.group(1).strip() if m else None


def set_value(text: str, key: str, value: str) -> str:
    """key 의 값을 바꾼다. 줄이 없으면 맨 끝에 추가한다. 다른 줄과 줄바꿈 방식은 그대로 둔다."""
    new, count = re.subn(rf"^{key}=[^\r\n]*", lambda _: f"{key}={value}", text, flags=re.M)
    if count:
        return new
    eol = "\r\n" if "\r\n" in text else "\n"
    if text and not text.endswith("\n"):
        text += eol
    return f"{text}{key}={value}{eol}"


def replace_secrets(env: str, example: str) -> tuple[str, list[str]]:
    """예시 값 그대로이거나 비어 있는 비밀번호를 새 값으로 바꾼다. (새 내용, 바꾼 이름들)"""
    changed = []
    for key in SECRET_KEYS:
        old = read_value(env, key)
        if old and old != read_value(example, key):
            continue
        new = secrets.token_hex(32)  # 0-9a-f 만 나와서 주소(URL)나 SQL 에 넣어도 안전하다
        if key == "POSTGRES_PASSWORD":
            url = read_value(env, "DATABASE_URL")
            if url and old:
                env = set_value(env, "DATABASE_URL", url.replace(f":{old}@", f":{new}@"))
        env = set_value(env, key, new)
        changed.append(key)
    if read_value(env, "S3_ACCESS_KEY") == OLD_ACCESS_KEY:
        env = set_value(env, "S3_ACCESS_KEY", read_value(example, "S3_ACCESS_KEY"))
        changed.append("S3_ACCESS_KEY")
    return env, changed


def change_db_password(env: str) -> None:
    """실행 중인 DB 의 비밀번호를 env 에 적힌 값으로 바꾼다. (DB 가 꺼져 있으면 켠다)"""
    user = read_value(env, "POSTGRES_USER") or "tennis"
    db = read_value(env, "POSTGRES_DB") or "tennis_pose"
    # docker-compose.yml 은 이 값이 없으면 멈추는데, 예전 .env 에는 아직 없을 수 있다
    environ = {**os.environ, "MINIO_ROOT_PASSWORD": read_value(env, "MINIO_ROOT_PASSWORD") or ""}
    subprocess.run(["docker", "compose", "up", "-d", "--wait", "db"], cwd=ROOT, env=environ, check=True)
    # 비밀번호가 명령줄에 보이지 않게 표준 입력으로 넘긴다
    sql = f"ALTER USER \"{user}\" PASSWORD '{read_value(env, 'POSTGRES_PASSWORD')}';"
    subprocess.run(["docker", "compose", "exec", "-T", "db", "psql", "-q", "-v", "ON_ERROR_STOP=1", "-U", user, "-d", db],
                   cwd=ROOT, env=environ, input=sql.encode(), check=True)


def secure(root: Path, change_db: Callable[[str], None]) -> list[str]:
    """root/.env 를 고치고 바꾼 이름들을 돌려준다. DB 변경이 실패하면 .env 는 그대로 둔다."""
    env_path = root / ".env"
    example = (root / ".env.example").read_bytes().decode("utf-8")
    if not env_path.exists():
        env_path.write_bytes(example.encode("utf-8"))
    env, changed = replace_secrets(env_path.read_bytes().decode("utf-8"), example)
    if not changed:
        return []
    # 새 값을 먼저 파일로 남긴 뒤 DB 를 바꾼다. 중간에 꺼져도 새 비밀번호를 잃지 않는다.
    tmp = root / ".env.new"
    tmp.write_bytes(env.encode("utf-8"))
    if "POSTGRES_PASSWORD" in changed:
        try:
            change_db(env)
        except (OSError, subprocess.CalledProcessError):
            tmp.unlink()
            raise
    tmp.replace(env_path)
    return changed


def main() -> int:
    try:
        changed = secure(ROOT, change_db_password)
    except (OSError, subprocess.CalledProcessError) as e:
        print(f"바꾸지 못했어요. Docker Desktop 이 켜져 있는지 확인해 주세요. (.env 는 그대로예요)\n{e}")
        return 1
    if not changed:
        print("예시 비밀번호가 없어요. 바꿀 것이 없습니다.")
        return 0
    print(f"새 값으로 바꿈: {', '.join(changed)}")
    print("이제 docker compose up -d 를 실행하세요.")
    if "JWT_SECRET" in changed:
        print("로그인이 풀리니 앱에서 다시 로그인하세요.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
