"""통합 테스트: 켜져 있는 서버에 앱과 똑같은 순서로 요청을 보내 처음부터 끝까지 확인한다.

사용법 (저장소 폴더에서, docker compose 로 서버를 켠 뒤):
  python server/scripts/e2e_check.py data/thetis/forehand_flat/p1_foreflat_s1.avi
  python server/scripts/e2e_check.py 내영상.mp4 --keep      # 끝나고 영상을 지우지 않기

단계마다 [통과]/[실패] 를 찍고, 하나라도 실패하면 종료 코드 1.
매번 새 시험 계정(e2e_...@example.com)을 만들고, 끝에 올린 영상을 지운다(영상 삭제 기능 확인).
표준 라이브러리만 쓰고, 촬영 가이드 검사용 사진을 뽑을 때만 OpenCV 를 쓴다 (없으면 그 단계는 건너뜀).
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

LEVELS = ("beginner", "intermediate", "advanced", "pro")
METRIC_CODES = {"knee_flexion", "elbow_angle", "shoulder_rotation", "contact_point", "follow_through"}


class Http:
    def __init__(self, api: str) -> None:
        self.api = api
        self.token: str | None = None

    def raw(self, method: str, url: str, data: bytes | None = None,
            headers: dict | None = None, timeout: float = 120) -> tuple[int, bytes, dict]:
        req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read(), dict(r.headers)
        except urllib.error.HTTPError as e:
            return e.code, e.read(), dict(e.headers)

    def call(self, method: str, path: str, body: dict | None = None,
             data: bytes | None = None, content_type: str | None = None) -> tuple[int, dict | list]:
        headers = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        if body is not None:
            data, content_type = json.dumps(body).encode("utf-8"), "application/json"
        if content_type:
            headers["Content-Type"] = content_type
        code, raw, _ = self.raw(method, self.api + path, data, headers)
        try:
            return code, json.loads(raw.decode("utf-8") or "{}")
        except ValueError:
            return code, {"_text": raw[:200].decode("utf-8", "replace")}


class Report:
    def __init__(self) -> None:
        self.fails = 0

    def check(self, name: str, ok: bool, detail: str = "") -> bool:
        print(f"  [{'통과' if ok else '실패'}] {name}" + (f"  ({detail})" if detail else ""))
        if not ok:
            self.fails += 1
        return ok


def frame_jpeg(video: Path) -> bytes | None:
    """영상 첫 1초 안의 한 프레임을 JPEG 로 (촬영 가이드가 보내는 사진 대신)."""
    try:
        import cv2
    except ImportError:
        return None
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    cap.set(cv2.CAP_PROP_POS_FRAMES, int(fps * 0.5))
    ok, img = cap.read()
    cap.release()
    if not ok:
        return None
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 80])
    return buf.tobytes() if ok else None


def multipart(field: str, filename: str, content: bytes, ctype: str) -> tuple[bytes, str]:
    b = uuid.uuid4().hex
    head = (f'--{b}\r\nContent-Disposition: form-data; name="{field}"; filename="{filename}"\r\n'
            f"Content-Type: {ctype}\r\n\r\n").encode("utf-8")
    return head + content + f"\r\n--{b}--\r\n".encode(), f"multipart/form-data; boundary={b}"


def main() -> int:
    ap = argparse.ArgumentParser(description="서버 통합 테스트 (앱 흐름 그대로)")
    ap.add_argument("video")
    ap.add_argument("--server", default="http://localhost:8000")
    ap.add_argument("--level", choices=LEVELS[:3], default="beginner")
    ap.add_argument("--keep", action="store_true", help="끝나고 영상·결과를 지우지 않기")
    ap.add_argument("--timeout", type=int, default=300, help="분석을 기다릴 최대 초")
    args = ap.parse_args()

    video = Path(args.video)
    if not video.exists():
        print(f"파일이 없습니다: {video}")
        return 1
    base = args.server.rstrip("/")
    http = Http(base + "/api/v1")
    r = Report()

    print("1. 서버 연결")
    try:
        code, raw, _ = http.raw("GET", base + "/health", timeout=10)
    except OSError as e:
        r.check("서버 켜짐", False, f"{base} 에 연결 안 됨: {e}. docker compose up -d 를 했나요?")
        return 1
    if not r.check("서버 켜짐 (/health)", code == 200, raw.decode()[:80]):
        return 1

    print("2. 회원가입·로그인")
    email, pw = f"e2e_{uuid.uuid4().hex[:8]}@example.com", "password123"
    code, body = http.call("POST", "/auth/signup", {"email": email, "password": pw, "nickname": "통합테스트",
                                                    "dominant_hand": "right", "skill_level": args.level})
    r.check("회원가입", code == 201, f"{code}")
    code, body = http.call("POST", "/auth/login", {"email": email, "password": pw})
    http.token = body.get("access_token") if isinstance(body, dict) else None
    if not r.check("로그인 (토큰 받기)", code == 200 and bool(http.token), f"{code}"):
        return 1
    code, body = http.call("GET", "/users/me")
    r.check("내 정보", code == 200 and body.get("email") == email and body.get("skill_level") == args.level)
    code, _ = http.call("POST", "/auth/login", {"email": email, "password": "wrong-password"})
    r.check("틀린 비밀번호는 거절", code == 401, f"{code}")

    print("3. 모범 동작 (기준 스윙)")
    code, refs = http.call("GET", "/references")
    if r.check("기준 스윙 목록", code == 200 and isinstance(refs, list) and len(refs) > 0,
               f"{len(refs) if isinstance(refs, list) else refs}"):
        code, ref = http.call("GET", f"/references/{refs[0]['id']}")
        pose = (ref.get("motion") or {}).get("pose") or []
        shape_ok = len(pose) > 0 and len(pose[0]) == 33 and len(pose[0][0]) == 2
        r.check("모범 동작 좌표 (프레임×33×[x,y])", code == 200 and shape_ok, f"{len(pose)}프레임")

    print("4. 촬영 가이드 사진 검사 (F1)")
    jpg = frame_jpeg(video)
    if jpg is None:
        print("  [건너뜀] OpenCV 가 없거나 프레임을 못 읽음")
    else:
        data, ctype = multipart("image", "frame.jpg", jpg, "image/jpeg")
        t0 = time.time()
        code, sc = http.call("POST", "/setup-check", data=data, content_type=ctype)
        ms = int((time.time() - t0) * 1000)
        codes = [c.get("code") for c in sc.get("checks", [])] if isinstance(sc, dict) else []
        r.check("전신·측면·거리 판정이 옴", code == 200 and codes == ["full_body", "side_view", "distance"],
                f"{ms}ms, 사람 {sc.get('person')}, 통과 {sc.get('ok')}" if isinstance(sc, dict) else str(code))

    print("5. 영상 올리기 (앱과 같은 4단계)")
    ext = video.suffix.lower().lstrip(".") or "mp4"
    ctype = "video/quicktime" if ext == "mov" else "video/mp4"
    code, up = http.call("POST", "/videos/upload-url", {"filename": f"swing.{ext}", "content_type": ctype,
                                                          "size": video.stat().st_size})
    if not r.check("업로드 주소 받기", code == 200 and "upload_url" in up, f"{code}"):
        return 1
    code, raw, _ = http.raw("PUT", up["upload_url"], video.read_bytes(), up.get("headers") or {"Content-Type": ctype})
    if not r.check("저장소(MinIO)로 영상 PUT", 200 <= code < 300,
                   f"{code} {raw[:120]!r}" if code >= 300 else f"{video.stat().st_size // 1024}KB"):
        return 1
    code, v = http.call("POST", "/videos", {"storage_path": up["storage_path"], "source": "upload",
                                            "stroke_type": "forehand"})
    if not r.check("영상 등록", code == 201 and "id" in v, f"{code}"):
        return 1
    code, a = http.call("POST", f"/videos/{v['id']}/analyses")
    if not r.check("분석 요청", code == 202 and a.get("status") in ("queued", "processing", "done"), f"{code}"):
        return 1

    print("6. 분석 결과 기다리기")
    t0, seen = time.time(), []
    while time.time() - t0 < args.timeout:
        code, a = http.call("GET", f"/analyses/{a['id']}")
        if a.get("status") not in seen:
            seen.append(a.get("status"))
        if a.get("status") in ("done", "failed"):
            break
        time.sleep(2)
    secs = round(time.time() - t0)
    if not r.check("분석 끝남 (done)", a.get("status") == "done",
                   f"{' → '.join(map(str, seen))}, {secs}초" + (f", 오류: {a.get('error_message')}" if a.get("error_message") else "")):
        if a.get("status") not in ("done", "failed"):
            print("  워커가 돌고 있나요? docker compose logs -f worker")
        return 1

    print("7. 결과 내용 확인 (F3·F4)")
    total = a.get("total_score")
    r.check("총점 0~100", isinstance(total, int) and 0 <= total <= 100, f"{total}점")
    codes = {m["code"] for m in a.get("metrics", [])}
    r.check("지표 5개", codes == METRIC_CODES, ", ".join(sorted(codes)))
    # 초급 최대 2개, 중급·상급 최대 3개 (상급은 구간 비교 1개 더). 기준 밖 지표가 적으면 더 적게 나온다
    most = {"beginner": 2, "intermediate": 3, "advanced": 4}[args.level]
    fbs = a.get("feedbacks", [])
    r.check(f"피드백 1~{most}개 (규칙 문장)",
            1 <= len(fbs) <= most and all(f["source"] == "rule" and f["message"] for f in fbs), f"{len(fbs)}개")
    for f in fbs:
        print(f"      - {f['message']}")
    # 기준 파일에 바로 위 단계가 없으면(지금 THETIS 임시 기준은 초급·상급만) 그다음 단계를 쓴다
    tl = a.get("target_level")
    r.check("목표 수준이 내 실력보다 위", tl in LEVELS and LEVELS.index(tl) > LEVELS.index(args.level),
            f"{args.level} → {tl}")
    sc = (a.get("details") or {}).get("setup_check")
    r.check("업로드 사전 검사 결과 (F2)", isinstance(sc, dict) and "ok" in sc,
            "없음" if not isinstance(sc, dict) else
            "촬영 조건 통과" if sc.get("ok") else "경고: " + ", ".join(sc.get("warnings", [])))
    for name, key, want_type in (("스켈레톤 영상", "result_video_url", "video/mp4"),
                                 ("관절 좌표", "keypoints_url", "application/json")):
        url = a.get(key)
        if not url:
            r.check(f"{name} 주소", False, "없음")
            continue
        code, raw, headers = http.raw("GET", url)
        got = headers.get("Content-Type", "")
        extra = ""
        if want_type == "video/mp4" and code == 200:
            extra = ", H.264" if b"avc1" in raw[:200_000] else ", H.264 아님 (폰에서 재생 안 될 수 있음)"
        r.check(f"{name} 내려받기", code == 200 and got.startswith(want_type) and len(raw) > 100,
                f"{code}, {len(raw) // 1024}KB{extra}")

    print("8. 기록·추이 (F5)")
    code, page = http.call("GET", "/analyses?page=1&size=50")
    r.check("분석 이력에 보임", code == 200 and any(i["id"] == a["id"] for i in page.get("items", [])),
            f"{page.get('total')}개")
    code, st = http.call("GET", "/analyses/stats")
    r.check("점수 추이에 보임", code == 200 and any(p["analysis_id"] == a["id"] for p in st.get("total_score", [])))

    if args.keep:
        print(f"\n영상을 남겨 둠 (계정 {email} / {pw})")
    else:
        print("9. 영상 삭제")
        result_url = a.get("result_video_url")
        code, _ = http.call("DELETE", f"/videos/{v['id']}")
        r.check("영상 삭제", code == 204, f"{code}")
        code, _ = http.call("GET", f"/analyses/{a['id']}")
        r.check("삭제 후 결과도 사라짐", code == 404, f"{code}")
        if result_url:
            code, _, _ = http.raw("GET", result_url)
            r.check("저장소의 결과 영상도 사라짐", code in (403, 404), f"{code}")

    print()
    if r.fails:
        print(f"실패 {r.fails}개. 위의 [실패] 줄을 확인하세요.")
        return 1
    print(f"모두 통과! 총점 {total}점 (분석 {secs}초)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
