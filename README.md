# 🎾 tennis_pose

테니스 스윙 영상을 분석해서 관절 각도를 재고, 기준 자세와 비교해 고칠 점을 알려주는 앱입니다.

- 앱: React Native (Expo)
- 서버: FastAPI + Celery + PostgreSQL
- 분석: MediaPipe Pose + OpenCV

## 처음부터 끝까지 한 번에 (빠른 시작)
PC(Windows) + 안드로이드 폰(USB 연결) 기준. 처음 한 번만 하는 것은 ★ 표시.

```powershell
# ★ 1. 받기·설치
git clone https://github.com/nangkongmu/tennis_pose.git
cd tennis_pose
py -3.12 -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. 서버 켜기 (Docker Desktop 먼저 켜기. 코드가 바뀌었으면 --build)
python server/scripts/secure_env.py   # ★ .env 를 만들고 비밀번호를 무작위 값으로 바꿈
docker compose up -d --build

# 3. 통합 테스트: 서버가 처음부터 끝까지 도는지 확인 (아래 "통합 테스트" 참고)
python server/scripts/e2e_check.py data/thetis/forehand_flat/p1_foreflat_s1.avi

# 4. 폰 앱 켜기 (폰에 Expo Go 설치, USB 연결)
cd app
npm install        # ★ 처음 한 번
npm run phone
```
폰에서 앱이 뜨면: 회원가입 → **촬영 가이드로 찍기** (또는 영상 올리기) → 결과(점수·피드백·스켈레톤 영상·모범 동작) → **기록**.

## 통합 테스트
서버를 켠 상태에서 앱과 **똑같은 순서**로 요청을 보내 모든 기능을 한 번에 확인합니다.
```powershell
.\venv\Scripts\Activate.ps1
python server/scripts/e2e_check.py data/thetis/forehand_flat/p1_foreflat_s1.avi                       # 초급으로
python server/scripts/e2e_check.py data/thetis/forehand_flat/p5_foreflat_s1.avi --level intermediate  # 중급으로
```
확인하는 것 (단계마다 `[통과]`/`[실패]`, 마지막에 "모두 통과!"):
1. 서버 연결 → 2. 회원가입·로그인 → 3. 모범 동작 데이터 → 4. 촬영 가이드 사진 검사(F1)
→ 5. 영상 올리기(업로드 주소 → MinIO 로 PUT → 등록 → 분석 요청) → 6. 분석 끝날 때까지 기다리기
→ 7. 점수·지표 5개·피드백·업로드 사전 검사(F2)·스켈레톤 영상·관절 좌표 → 8. 기록·추이(F5) → 9. 영상 삭제

매번 새 시험 계정을 만들고 끝에 올린 영상을 지웁니다. 지우지 않으려면 `--keep`.
코드만 시험하려면 (서버 없이): `pytest` (Python 전체), `cd app; npm test; npm run typecheck` (앱).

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
- 위에서 만드는 v1 기준은 지금 채점에 쓰지 않습니다 (실력 추정 모델에만 필요). 채점 버전은 `analysis/scoring.py` 의 `STANDARDS_VERSION` 입니다.

### 100점 기준(프로 선수) 다시 만들기
측면 포핸드가 하나씩 들어 있는 구간(초)을 골라 넣습니다. 첫 구간이 앱의 모범 동작이 됩니다.
`--bad-backswing 2` 는 2번째 구간에서 백스윙 끝이 잘못 잡혀서, 그 값을 관절별 기준에서 뺀다는 뜻입니다.
```powershell
python training/pro_reference.py --name 알카라스 --bad-backswing 2 `
  --segment 슬로모션.mp4 45.9 49.7 --segment 슬로모션.mp4 53.0 57.0 `
  --segment 보통속도.mp4 4.27 6.33 --segment 보통속도.mp4 8.1 10.17 --segment 보통속도.mp4 11.77 13.83 `
  --segment 보통속도.mp4 14.8 16.87 --segment 보통속도.mp4 19.37 21.43 --segment 보통속도.mp4 23.63 25.7
```

뒤에서 찍은 영상은 각도와 타점이 다르게 보여 채점에 쓸 수 없습니다. 대신 앱에서 '뒤에서' 버튼으로 보는 모범 동작으로 넣습니다.
```powershell
python training/pro_motion.py 영상.mp4 --title "알카라스 포핸드 (뒤에서)" --start 8.967 --backswing-end 9.367 --impact 9.633 --end 9.967
```

## 점수와 피드백 보기
```powershell
python -m analysis.coach data/thetis/forehand_flat/p5_foreflat_s1.avi                    # 실력은 모델이 추정
python -m analysis.coach data/thetis/forehand_flat/p5_foreflat_s1.avi --level intermediate # 내 실력 지정
```
비교 기준은 실력과 상관없이 **알카라스의 측면 포핸드(100점)** 입니다 (`models/standards_v3.json`). 초급은 피드백 2개(숫자 없이), 중급·상급은 3개(숫자 포함),
상급은 기준 스윙과 구간별 비교(DTW)가 하나 더 붙습니다.

관절별 세부 분석: 관절 12곳(어깨·팔꿈치·손목·골반·무릎·발목을 치는 쪽/반대쪽으로 나눔 + 몸통)의 각도를
백스윙·임팩트·팔로스루마다 재서 기준과 비교합니다. 총점에는 들어가지 않고, 잘 안 보이는 관절은 "안 보임"으로 둡니다.
계산은 `analysis/joints.py`, 앱에서는 결과 화면 맨 아래 "관절별 자세히 보기"에 나옵니다.

왼쪽·오른쪽 바로잡기: 옆에서 찍으면 두 팔·두 다리가 겹쳐 MediaPipe 가 몇 프레임씩 좌우를 바꿔 부를 때가 있습니다.
`analysis/side_fixer.py` 가 이런 프레임을 찾아 자동으로 되돌립니다. 뒤바뀐 채로 약 0.3초 넘게 이어지면 고치지 못할 수 있습니다.

## 서버 켜기 (Docker)
Docker Desktop 을 켠 뒤, 저장소 폴더에서:
```powershell
python server/scripts/secure_env.py   # 처음 한 번만: .env 를 만들고 비밀번호를 무작위 값으로 바꿈
docker compose up -d --build    # DB·Redis·MinIO·API·분석 워커 5개가 켜짐 (처음엔 5~10분)
docker compose ps               # 5개가 모두 Up 인지 확인 (minio-init 은 저장소 준비만 하고 끝나는 것이 정상)
```
- API 문서: http://localhost:8000/docs  (여기서 바로 눌러서 시험 가능)
- MinIO 화면: http://localhost:9001  (아이디 `.env`의 MINIO_ROOT_USER, 비밀번호 MINIO_ROOT_PASSWORD)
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
2. `POST /videos/upload-url` 에 영상 크기(`size`, 바이트)를 알리고 → 받은 주소로 영상 PUT (MinIO 로 바로)
3. `POST /videos` 업로드 완료 등록 → `POST /videos/{id}/analyses` 분석 요청
4. `GET /analyses/{id}` 를 몇 초마다 확인 (`queued` → `processing` → `done`/`failed`)
- 시험용 지름길: `POST /videos/upload` 에 파일을 바로 올리면 2~3을 한 번에 함
- 그 밖에: `GET /analyses?page=1` 이력, `GET /analyses/stats` 추이, `DELETE /videos/{id}`, `GET /references`

막아 둔 것 (한도는 `server/app/config.py`)
- 로그인: 한 이메일로 15분에 10번 틀리면 잠시 막힘. 가입: 한 주소에서 1시간에 20번까지
- 영상 200MB 초과는 올리기 전에 거절. 올리기만 하고 등록하지 않은 영상은 24시간 뒤 자동 삭제
- 서버는 영상 버킷만 쓸 수 있는 전용 계정으로 저장소에 접속 (관리자 계정은 MinIO 화면용)

피드백은 규칙 문장만 씁니다 (Claude API 안 씀, `source` 는 항상 `rule`).
서버는 이 PC 에서만 접속됩니다. USB 로 연결한 폰은 `adb reverse` 로 접속하니 그대로 쓰면 됩니다.
같은 와이파이의 폰에서 USB 없이 접속하려면 `.env` 에 `BIND_ADDRESS=0.0.0.0` 과 `S3_PUBLIC_ENDPOINT_URL=http://PC의IP:9000` 을 넣고 `docker compose up -d` 를 다시 하세요. 다른 기기도 접속할 수 있게 되니 믿을 수 있는 네트워크에서만 쓰세요.

`.env` 의 `POSTGRES_PASSWORD` 는 직접 고치지 마세요. 이미 만들어진 DB 에는 적용되지 않습니다. `python server/scripts/secure_env.py` 가 DB 와 `.env` 를 같이 바꿔 줍니다.

### 서버 테스트
```powershell
pytest server/tests     # DB·MinIO 없이 도는 테스트 (SQLite + 가짜 저장소)
```

## 폰 앱
자세한 내용은 [app/README.md](app/README.md). 요약: 서버 켜기 → `cd app` → `npm run phone`.

### 업로드 사전 검사 (F2)
영상을 올리면 서버가 **앞부분 1초**(스윙 전 준비 자세)로 전신·측면·거리를 먼저 봅니다.
안 맞아도 분석은 하지만, 결과 화면 맨 위에 노란 경고("옆으로 서 주세요" 등)를 띄웁니다.
결과 JSON 에서는 `details.setup_check` (`ok`, `warnings`).

## 데모 영상 찍기
폰 화면을 그대로 녹화합니다 (폰 USB 연결, 앱 켜 둔 상태).
```powershell
adb shell screenrecord --time-limit 180 /sdcard/demo.mp4   # 녹화 시작 (최대 3분, 멈추려면 Ctrl+C)
#  → 폰에서: 로그인 → 촬영 가이드로 찍기 → 결과 → 모범 동작 → 기록 순서로 보여 주기
adb pull /sdcard/demo.mp4 data/demo.mp4                     # PC 로 가져오기
adb shell rm /sdcard/demo.mp4                               # 폰에서 지우기
```
`data/` 는 Git 에 올라가지 않으니 영상은 따로 공유하세요.

## 배포: 폰에 앱 설치 (APK)
Expo Go 없이 폰에 바로 깔리는 APK 를 만듭니다. Expo 계정(무료)이 필요하고, 빌드는 Expo 서버에서 합니다(약 10~20분).
```powershell
cd app
npm install -g eas-cli      # ★ 처음 한 번
eas login                   # ★ Expo 계정으로 로그인
eas build -p android --profile apk
```
끝나면 나오는 링크(또는 QR)로 폰에서 APK 를 받아 설치합니다 ("출처를 알 수 없는 앱" 허용 필요).
- APK 도 서버는 PC 에 있습니다. 폰을 USB 로 꽂고 `adb reverse tcp:8000 tcp:8000` 과 `adb reverse tcp:9000 tcp:9000` 을 한 뒤 쓰세요.
- 다른 서버 주소를 쓰려면 로그인 화면의 "서버 주소" 를 바꾸거나 `app/eas.json` 의 `EXPO_PUBLIC_API_URL` 을 바꿔 다시 빌드합니다.
- `http://` 주소로 접속할 수 있게 `app.json` 에 `usesCleartextTraffic` 을 켜 두었습니다 (정식 서버를 https 로 올리면 끌 것).
- 서버를 인터넷(클라우드)에 올리는 것은 아직 안 했습니다. 올릴 때는 `.env` 의 비밀번호·`JWT_SECRET` 을 꼭 새로 바꾸세요.

## 자주 나는 문제
| 증상 | 해결 |
|------|------|
| 앱에서 "서버에 연결할 수 없어요" | `docker compose ps` 로 서버 확인 → USB 다시 꽂았으면 `npm run phone` 다시 |
| 영상 올리기 실패 (포트 9000) | `adb reverse tcp:9000 tcp:9000` |
| 분석이 계속 "대기 중" | `docker compose restart worker` (멈춘 분석을 다시 시작함). 그래도면 `docker compose logs -f worker` |
| 분석 실패 "사람을 거의 찾지 못했어요" | 전신이 나오게 측면에서 다시 찍기 |
| 서버 코드를 고쳤는데 그대로임 | `docker compose up -d --build` |
| 분석 실패 "스윙을 찾지 못했어요" | 가만히 서 있거나 치는 팔이 안 보이는 영상. 스윙이 보이게 다시 찍기 |
| 점수가 이상함 | 앱 홈의 "실력·치는 손 바꾸기"에서 치는 손 확인 (THETIS 영상은 좌우가 뒤집혀 있어 왼손으로 두어야 맞음) |
| 통합 테스트 `[실패]` | 그 줄의 괄호 안 설명을 보고, 워커 로그 확인 |
