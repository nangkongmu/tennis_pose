from datetime import datetime, timedelta, timezone

from tests.conftest import signup_and_login, video_file


def test_upload_then_get_result_json(client, auth, storage):
    """완료 기준: 영상 업로드 → 분석 결과 JSON."""
    r = client.post("/api/v1/videos/upload", headers=auth, files=video_file())
    assert r.status_code == 202, r.text
    analysis_id = r.json()["id"]

    r = client.get(f"/api/v1/analyses/{analysis_id}", headers=auth)
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "done", body
    assert 0 <= body["total_score"] <= 100
    assert 25 <= body["impact_frame"] <= 35  # 합성 스윙의 임팩트는 30 근처
    assert body["result_video_url"].startswith("http://storage.test/results/")
    codes = {m["code"] for m in body["metrics"]}
    assert codes == {"knee_flexion", "elbow_angle", "shoulder_rotation", "contact_point", "follow_through"}
    for m in body["metrics"]:
        assert len(m["reference"]) == 2 and m["reference"][0] <= m["reference"][1]
    assert body["feedbacks"], "피드백이 최소 1개는 있어야 한다"
    assert all(f["source"] == "rule" for f in body["feedbacks"])
    assert [f["priority"] for f in body["feedbacks"]] == list(range(1, len(body["feedbacks"]) + 1))
    # 결과 파일이 저장소에 올라갔다
    assert any(k.endswith("skeleton.mp4") for k in storage.files)
    assert any(k.endswith("keypoints.json") for k in storage.files)


def test_beginner_gets_at_most_two_feedbacks(client, storage):
    headers = signup_and_login(client, "b@test.com", skill_level="beginner")
    aid = client.post("/api/v1/videos/upload", headers=headers, files=video_file()).json()["id"]
    body = client.get(f"/api/v1/analyses/{aid}", headers=headers).json()
    assert body["target_level"] == "pro"  # 실력과 상관없이 알카라스 기준
    assert len(body["feedbacks"]) <= 2


def test_presigned_flow(client, auth, storage):
    r = client.post("/api/v1/videos/upload-url", headers=auth, json={"filename": "my swing.MOV", "size": 10})
    assert r.status_code == 200
    path = r.json()["storage_path"]
    assert path.startswith("videos/") and path.endswith(".mov")

    # 아직 안 올렸으면 등록 거절
    r = client.post("/api/v1/videos", headers=auth, json={"storage_path": path})
    assert r.status_code == 400

    storage.files[path] = b"fake video"  # 앱이 업로드 URL 로 PUT 했다고 치기
    r = client.post("/api/v1/videos", headers=auth,
                    json={"storage_path": path, "source": "camera", "setup_check": {"full_body": True}})
    assert r.status_code == 201, r.text
    video_id = r.json()["id"]

    r = client.post(f"/api/v1/videos/{video_id}/analyses", headers=auth)
    assert r.status_code == 202
    assert r.json()["status"] == "done"
    assert client.get(f"/api/v1/videos/{video_id}", headers=auth).json()["fps"] == 30


def test_bad_extension_and_foreign_path(client, auth):
    r = client.post("/api/v1/videos/upload-url", headers=auth, json={"filename": "virus.exe", "size": 10})
    assert r.status_code == 400
    r = client.post("/api/v1/videos", headers=auth, json={"storage_path": "videos/999/x.mp4"})
    assert r.status_code == 400


def test_failed_analysis_has_reason(client, auth):
    aid = client.post("/api/v1/videos/upload", headers=auth, files=video_file(b"broken")).json()["id"]
    body = client.get(f"/api/v1/analyses/{aid}", headers=auth).json()
    assert body["status"] == "failed"
    assert "사람" in body["error_message"]
    assert body["metrics"] == [] and body["total_score"] is None


def test_reanalysis_replaces_rows(client, auth):
    aid = client.post("/api/v1/videos/upload", headers=auth, files=video_file()).json()["id"]
    first = client.get(f"/api/v1/analyses/{aid}", headers=auth).json()
    r = client.post(f"/api/v1/videos/{first['video_id']}/analyses", headers=auth)
    assert r.json()["id"] == aid
    again = client.get(f"/api/v1/analyses/{aid}", headers=auth).json()
    assert len(again["metrics"]) == len(first["metrics"]) == 5


def test_other_user_cannot_see(client, auth):
    aid = client.post("/api/v1/videos/upload", headers=auth, files=video_file()).json()["id"]
    other = signup_and_login(client, "c@test.com")
    assert client.get(f"/api/v1/analyses/{aid}", headers=other).status_code == 404
    vid = client.get(f"/api/v1/analyses/{aid}", headers=auth).json()["video_id"]
    assert client.delete(f"/api/v1/videos/{vid}", headers=other).status_code == 404


def test_history_stats_and_delete(client, auth, storage):
    ids = [client.post("/api/v1/videos/upload", headers=auth, files=video_file()).json()["id"] for _ in range(3)]

    page = client.get("/api/v1/analyses?page=1&size=2", headers=auth).json()
    assert page["total"] == 3 and len(page["items"]) == 2
    assert page["items"][0]["id"] == ids[-1]  # 최신 먼저

    stats = client.get("/api/v1/analyses/stats", headers=auth).json()
    assert [p["analysis_id"] for p in stats["total_score"]] == ids  # 오래된 것부터
    assert len(stats["metrics"]["knee_flexion"]) == 3

    vid = client.get(f"/api/v1/analyses/{ids[0]}", headers=auth).json()["video_id"]
    before = len(storage.files)
    assert client.delete(f"/api/v1/videos/{vid}", headers=auth).status_code == 204
    assert client.get(f"/api/v1/analyses/{ids[0]}", headers=auth).status_code == 404
    assert len(storage.files) == before - 3  # 원본, 관절 좌표, 스켈레톤 영상


def test_references(client, auth):
    refs = client.get("/api/v1/references", headers=auth).json()
    assert len(refs) == 1
    assert set(refs[0]["metric_ranges"]) >= {"knee_angle_impact", "contact_point"}
    detail = client.get(f"/api/v1/references/{refs[0]['id']}", headers=auth).json()
    assert len(detail["motion"]["pose"]) == 60  # 모범 동작 60프레임
    assert len(detail["motion"]["back"]["pose"]) == 60  # 뒤에서 본 모습
    assert 0.5 < detail["motion"]["back"]["duration_sec"] < 2
    assert client.get("/api/v1/references/999", headers=auth).status_code == 404


def test_internal_error_is_not_shown_to_user(client, auth):
    aid = client.post("/api/v1/videos/upload", headers=auth, files=video_file(b"crash")).json()["id"]
    body = client.get(f"/api/v1/analyses/{aid}", headers=auth).json()
    assert body["status"] == "failed"
    assert "secret" not in body["error_message"] and "다시" in body["error_message"]


def test_too_big_video_is_rejected_and_removed(client, auth, storage, monkeypatch):
    from app.config import get_settings

    path = client.post("/api/v1/videos/upload-url", headers=auth, json={"size": 10}).json()["storage_path"]
    storage.files[path] = b"x" * (1024 * 1024 + 1)
    object.__setattr__(get_settings(), "max_upload_mb", 1)
    r = client.post("/api/v1/videos", headers=auth, json={"storage_path": path})
    assert r.status_code == 413
    assert path not in storage.files


def test_queue_down_marks_failed_and_can_retry(client, auth, storage, monkeypatch):
    from app.routers import videos

    path = client.post("/api/v1/videos/upload-url", headers=auth, json={"size": 10}).json()["storage_path"]
    storage.files[path] = b"fake video"
    vid = client.post("/api/v1/videos", headers=auth, json={"storage_path": path}).json()["id"]

    def down(_):
        raise ConnectionError("redis down")

    with monkeypatch.context() as mp:
        mp.setattr(videos, "enqueue_analysis", down)
        assert client.post(f"/api/v1/videos/{vid}/analyses", headers=auth).status_code == 503
    aid = client.get(f"/api/v1/videos/{vid}", headers=auth).json()["analysis_id"]
    assert client.get(f"/api/v1/analyses/{aid}", headers=auth).json()["status"] == "failed"
    assert client.post(f"/api/v1/videos/{vid}/analyses", headers=auth).json()["status"] == "done"


def test_worker_restart_resumes_unfinished(client, auth, storage, monkeypatch):
    """서버를 껐다 켜서 큐가 비어도 '대기 중'에 멈추지 않는다."""
    from app.routers import videos
    from app.workers.tasks import process_analysis, requeue_unfinished

    monkeypatch.setattr(videos, "enqueue_analysis", lambda _: None)  # 큐에 넣은 뒤 사라진 상황
    aid = client.post("/api/v1/videos/upload", headers=auth, files=video_file()).json()["id"]
    assert client.get(f"/api/v1/analyses/{aid}", headers=auth).json()["status"] == "queued"
    assert requeue_unfinished() == [aid]
    assert client.get(f"/api/v1/analyses/{aid}", headers=auth).json()["status"] == "done"
    assert requeue_unfinished() == []

    def must_not_run(*_, **__):
        raise AssertionError("끝난 분석을 또 돌리면 안 된다")

    assert process_analysis(aid, runner=must_not_run) == "done"


def test_delete_while_processing_cleans_up(client, auth, storage, monkeypatch):
    from app.routers import videos
    from app.workers.tasks import process_analysis
    from tests.conftest import fake_runner

    monkeypatch.setattr(videos, "enqueue_analysis", lambda _: None)
    body = client.post("/api/v1/videos/upload", headers=auth, files=video_file()).json()

    def runner(*args, **kwargs):
        assert client.delete(f"/api/v1/videos/{body['video_id']}", headers=auth).status_code == 204
        return fake_runner(*args, **kwargs)

    assert process_analysis(body["id"], runner=runner) == "missing"
    assert storage.files == {}


def test_profile_hand_is_used(client, storage, monkeypatch):
    from app.services import analysis_runner
    from tests.conftest import fake_runner

    seen = []

    def runner(*args, **kwargs):
        seen.append(kwargs["hand"])
        return fake_runner(*args, **kwargs)

    monkeypatch.setattr(analysis_runner, "run_analysis", runner)
    headers = signup_and_login(client, "left@test.com", dominant_hand="left")
    client.post("/api/v1/videos/upload", headers=headers, files=video_file())
    assert seen == ["left"]


def test_too_big_video_is_rejected_before_upload(client, auth):
    limit = 200 * 1024 * 1024
    url = "/api/v1/videos/upload-url"
    assert client.post(url, headers=auth, json={"size": limit}).status_code == 200
    assert client.post(url, headers=auth, json={"size": limit + 1}).status_code == 413
    assert client.post(url, headers=auth, json={"size": 0}).status_code == 422
    assert client.post(url, headers=auth, json={}).status_code == 422


def test_direct_upload_checks_size_before_reading(client, auth):
    url = "/api/v1/videos/upload"
    r = client.post(url, headers={**auth, "Content-Length": str(300 * 1024 * 1024)}, content=b"")
    assert r.status_code == 413
    r = client.post(url, headers=auth, content=iter([b"x"]))  # 크기를 안 알리는 방식
    assert r.status_code == 411


def test_cleanup_removes_only_old_unregistered(client, auth, storage):
    from app.workers.tasks import cleanup_unregistered

    old = datetime.now(timezone.utc) - timedelta(hours=25)
    storage.files["videos/1/lost.mp4"] = b"x"
    storage.uploaded["videos/1/lost.mp4"] = old
    # DB 에 영상이 하나도 없으면 (DB 를 잃어버렸을 수 있으니) 아무것도 지우지 않는다
    assert cleanup_unregistered(storage) == []

    client.post("/api/v1/videos/upload", headers=auth, files=video_file())
    registered = next(k for k in storage.files if k.startswith("videos/") and "lost" not in k)
    result = next(k for k in storage.files if k.startswith("results/"))
    storage.uploaded[registered] = storage.uploaded[result] = old
    storage.files["videos/1/uploading.mp4"] = b"x"  # 방금 올린 것

    assert cleanup_unregistered(storage) == ["videos/1/lost.mp4"]
    assert {registered, result, "videos/1/uploading.mp4"} <= set(storage.files)
