"""켜져 있는 서버의 가입·로그인·업로드 제한을 영상 없이 빠르게 확인한다 (표준 라이브러리만 씀).

사용법 (서버를 켠 뒤): python server/scripts/smoke_check.py
분석 결과까지 보려면 진짜 스윙 영상으로 e2e_check.py 를 쓴다. 매번 새 계정을 만들고 올린 파일은 지운다.
"""

from __future__ import annotations

import sys
import time
import uuid

from e2e_check import Http, Report

BASE = "http://localhost:8000"


def wait_until_up(http: Http, seconds: int = 120) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        try:
            if http.raw("GET", BASE + "/health", timeout=5)[0] == 200:
                return True
        except OSError:
            pass
        time.sleep(2)
    return False


def main() -> int:
    http, r = Http(BASE + "/api/v1"), Report()
    if not r.check("서버 켜짐", wait_until_up(http)):
        return 1

    email, pw = f"smoke_{uuid.uuid4().hex[:8]}@example.com", "password123"
    code, _ = http.call("POST", "/auth/signup", {"email": email, "password": pw})
    r.check("회원가입", code == 201, f"{code}")
    code, body = http.call("POST", "/auth/login", {"email": email, "password": pw})
    http.token = body.get("access_token")
    if not r.check("로그인", code == 200 and bool(http.token), f"{code}"):
        return 1

    code, _ = http.call("POST", "/videos/upload-url", {"size": 10**9})
    r.check("너무 큰 영상은 올리기 전에 거절", code == 413, f"{code}")

    data = b"not a real video"
    code, up = http.call("POST", "/videos/upload-url", {"size": len(data)})
    if not r.check("업로드 주소 받기", code == 200, f"{code}"):
        return 1
    code, _, _ = http.raw("PUT", up["upload_url"], data * 2, up["headers"])
    r.check("말한 크기와 다르면 저장소가 거절", code == 403, f"{code}")
    code, raw, _ = http.raw("PUT", up["upload_url"], data, up["headers"])
    r.check("저장소에 올리기", code == 200, f"{code} {raw[:200]!r}")
    code, v = http.call("POST", "/videos", {"storage_path": up["storage_path"]})
    if r.check("영상 등록", code == 201, f"{code}"):
        code, a = http.call("POST", f"/videos/{v['id']}/analyses")
        for _ in range(60):  # 영상이 아니니 '실패'로 끝나야 정상이다 (워커가 도는지 확인)
            if code >= 300 or a.get("status") in ("done", "failed"):
                break
            time.sleep(2)
            code, a = http.call("GET", f"/analyses/{a['id']}")
        r.check("워커가 분석을 처리함", a.get("status") == "failed", f"{a.get('status')}: {a.get('error_message')}")
        code, _ = http.call("DELETE", f"/videos/{v['id']}")
        r.check("영상 삭제", code == 204, f"{code}")

    codes = [http.call("POST", "/auth/login", {"email": email, "password": "wrong"})[0] for _ in range(11)]
    r.check("비밀번호를 10번 틀리면 막힘", codes == [401] * 10 + [429], f"{codes}")

    print("모두 통과" if r.fails == 0 else f"실패 {r.fails}개")
    return 1 if r.fails else 0


if __name__ == "__main__":
    sys.exit(main())
