# 🎾 tennis_pose

테니스 스윙 영상을 분석해서 관절 각도를 재고, 기준 자세와 비교해 고칠 점을 알려주는 앱입니다.

- 앱: React Native (Expo)
- 서버: FastAPI + Celery + PostgreSQL
- 분석: MediaPipe Pose + OpenCV

## 시작하기 (Windows)
```powershell
git clone https://github.com/nangkongmu/tennis_pose.git
cd tennis_pose
py -3.12 -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env   # 그리고 .env 에 실제 키 입력
```

자세한 설계와 규칙은 [CLAUDE.md](CLAUDE.md)를 보세요.

## 스윙 영상 분석해 보기
```powershell
.\venv\Scripts\Activate.ps1
python -m analysis.cli data/thetis/forehand_flat/p1_foreflat_s1.avi   # 영상 1개
python -m analysis.cli data/thetis/forehand_flat --limit 5            # 폴더에서 5개
```
결과는 `data/preview/`에 생깁니다: `_skeleton.mp4`(스켈레톤 영상), `_impact.jpg`(임팩트 사진), `_metrics.json`(지표 값).
처음 실행하면 MediaPipe 포즈 모델(약 9MB)을 `models/`에 자동으로 내려받습니다.

## 기준 범위·실력 모델 만들기 (학습)
```powershell
.\venv\Scripts\Activate.ps1
python training/extract.py --thetis   # 1. 영상 → 관절 좌표 (오래 걸림, 이미 한 영상은 건너뜀)
python training/features.py           # 2. 특징값 약 30개 → data/features.csv
python training/standards.py          # 3. 실력별 기준 범위 → models/standards_v1.json, reference_v1.json
python training/train.py              # 4. 실력 추정 모델 → models/skill_v1.pkl, report_v1.json
```
- 영상은 `data/raw/{beginner|intermediate|advanced|pro}/forehand/{사람ID}_{번호}.mp4` 에 넣습니다.
- `data/raw` 에 영상이 없으면 THETIS(`data/thetis/`)로 **임시 기준**을 만듭니다. THETIS는 정면 촬영이고
  초급·상급만 있어서, 측면 영상이 모이면 위 명령을 다시 실행해 기준을 바꿔야 합니다.
- 관절이 잘못 잡힌 영상은 `data/excluded.txt` 에 이름을 한 줄씩 적으면 빠집니다.

## 점수와 피드백 보기
```powershell
python -m analysis.coach data/thetis/forehand_flat/p5_foreflat_s1.avi                    # 실력은 모델이 추정
python -m analysis.coach data/thetis/forehand_flat/p5_foreflat_s1.avi --level intermediate # 내 실력 지정
```
비교 기준은 '내 실력보다 한 단계 위'입니다. 초급은 피드백 2개(숫자 없이), 중급·상급은 3개(숫자 포함),
상급은 기준 스윙과 구간별 비교(DTW)가 하나 더 붙습니다.

## 서버 켜기 (Docker)
Docker Desktop 을 켠 뒤, 저장소 폴더에서:
```powershell
copy .env.example .env          # 처음 한 번만 (이미 있으면 건너뛰기)
docker compose up -d --build    # DB·Redis·MinIO·API·분석 워커 5개가 켜짐 (처음엔 5~10분)
docker compose ps               # 모두 Up 인지 확인
```
- API 문서: http://localhost:8000/docs  (여기서 바로 눌러서 시험 가능)
- MinIO 화면: http://localhost:9001  (아이디 `.env`의 S3_ACCESS_KEY, 비밀번호 S3_SECRET_KEY)
- 끄기: `docker compose down`  (데이터는 남음) / 데이터까지 지우기: `docker compose down -v`
- 워커 로그 보기: `docker compose logs -f worker`

### 영상 올려서 결과 JSON 받아 보기
```powershell
.\venv\Scripts\Activate.ps1
python server/scripts/try_upload.py data/thetis/forehand_flat/p1_foreflat_s1.avi
```
시험용 계정으로 로그인 → 영상 업로드 → 분석이 끝날 때까지 기다렸다가 결과 JSON 을 보여 줍니다
(`data/preview/{영상이름}_server.json` 에도 저장). 맨 끝 주소를 브라우저에 붙이면 스켈레톤 영상이 나옵니다.

### API 흐름 (앱이 쓸 순서, 모두 `/api/v1` 아래)
1. `POST /auth/signup` → `POST /auth/login` 으로 토큰 받기
2. `POST /videos/upload-url` → 받은 주소로 영상 PUT (MinIO 로 바로)
3. `POST /videos` 업로드 완료 등록 → `POST /videos/{id}/analyses` 분석 요청
4. `GET /analyses/{id}` 를 몇 초마다 확인 (`queued` → `processing` → `done`/`failed`)
- 시험용 지름길: `POST /videos/upload` 에 파일을 바로 올리면 2~3을 한 번에 함
- 그 밖에: `GET /analyses?page=1` 이력, `GET /analyses/stats` 추이, `DELETE /videos/{id}`, `GET /references`

피드백은 규칙 문장만 씁니다 (Claude API 안 씀, `source` 는 항상 `rule`).
폰에서 접속하려면 `.env` 의 `S3_PUBLIC_ENDPOINT_URL` 을 `http://PC의IP:9000` 으로 바꾸고 `docker compose up -d` 를 다시 하세요.

### 서버 테스트
```powershell
pytest server/tests     # DB·MinIO 없이 도는 테스트 (SQLite + 가짜 저장소)
```
