"""서버에 영상 1개를 올리고 분석 결과 JSON 을 받아 보는 스크립트 (표준 라이브러리만 씀).

사용법 (저장소 폴더에서, docker compose 로 서버를 켠 뒤):
  python server/scripts/try_upload.py data/thetis/forehand_flat/p1_foreflat_s1.avi
  python server/scripts/try_upload.py 내영상.mp4 --level intermediate

처음엔 시험용 계정(test@example.com)을 만들고, 그다음부터는 그 계정으로 로그인한다.
결과는 화면에 찍고 data/preview/{영상이름}_server.json 에도 저장한다.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path


def call(method: str, url: str, token: str | None = None, body: dict | None = None,
         data: bytes | None = None, content_type: str | None = None) -> dict:
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if body is not None:
        data, content_type = json.dumps(body).encode("utf-8"), "application/json"
    if content_type:
        headers["Content-Type"] = content_type
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        return {"_status": e.code, **json.loads(e.read().decode("utf-8") or "{}")}


def multipart(path: Path) -> tuple[bytes, str]:
    boundary = uuid.uuid4().hex
    head = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{path.name}"\r\n'
            f"Content-Type: application/octet-stream\r\n\r\n").encode("utf-8")
    return head + path.read_bytes() + f"\r\n--{boundary}--\r\n".encode(), f"multipart/form-data; boundary={boundary}"


def main() -> int:
    ap = argparse.ArgumentParser(description="서버로 영상 분석해 보기")
    ap.add_argument("video")
    ap.add_argument("--server", default="http://localhost:8000")
    ap.add_argument("--email", default="test@example.com")
    ap.add_argument("--password", default="password123")
    ap.add_argument("--level", choices=["beginner", "intermediate", "advanced"], default="beginner")
    args = ap.parse_args()

    video = Path(args.video)
    if not video.exists():
        print(f"파일이 없습니다: {video}")
        return 1
    api = args.server.rstrip("/") + "/api/v1"

    call("POST", f"{api}/auth/signup", body={"email": args.email, "password": args.password,
                                             "skill_level": args.level})
    login = call("POST", f"{api}/auth/login", body={"email": args.email, "password": args.password})
    token = login.get("access_token")
    if not token:
        print("로그인 실패:", login)
        return 1
    call("PATCH", f"{api}/users/me", token, body={"skill_level": args.level})

    print(f"업로드 중: {video.name} ...")
    data, ctype = multipart(video)
    a = call("POST", f"{api}/videos/upload", token, data=data, content_type=ctype)
    if "id" not in a:
        print("업로드 실패:", a)
        return 1

    print(f"분석 #{a['id']} 대기 중", end="", flush=True)
    for _ in range(120):  # 최대 4분
        a = call("GET", f"{api}/analyses/{a['id']}", token)
        if a.get("status") in ("done", "failed"):
            break
        print(".", end="", flush=True)
        time.sleep(2)
    print()

    text = json.dumps(a, ensure_ascii=False, indent=2)
    print(text)
    out = Path("data/preview") / f"{video.stem}_server.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(f"\n상태: {a.get('status')}  총점: {a.get('total_score')}  (저장: {out})")
    if a.get("result_video_url"):
        print("스켈레톤 영상 (브라우저에 붙여넣기, 1시간 유효):\n" + a["result_video_url"])
    return 0 if a.get("status") == "done" else 1


if __name__ == "__main__":
    sys.exit(main())
