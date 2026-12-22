# 테니스 자세 코칭 앱 (tennis_pose)

테니스 스윙 영상에서 관절 위치를 찾아 각도를 계산하고, 기준 자세와 비교해 고칠 점을 쉬운 문장으로 알려주는 앱.
포즈 모델은 직접 학습하지 않고 MediaPipe Pose를 사용한다.

## MVP 범위
- 스트로크: **포핸드만** (백핸드·서브·발리는 나중에)
- 촬영 방향: **측면만**
- 분석: 규칙 기반 + 프로/코치 스윙 비교 (DTW)
- 인식 대상: 사람 관절만 (라켓·공 제외)
- 모범 자세: 2D 스켈레톤 애니메이션 (3D 아바타는 나중에)

## 핵심 기능
- F1 실시간 촬영 가이드: 전신 노출, 측면, 거리, 폰 수평, 폰 고정을 체크 → 통과 시 3초 후 자동 녹화
- F2 업로드 분석: 앞부분 프레임으로 촬영 조건 먼저 검사, 안 맞으면 경고
- F3 결과: 스켈레톤 영상, 지표 점수(무릎 굽힘, 팔꿈치 각도, 어깨 회전, 타점, 팔로스루), 총점 100점
- F4 피드백: 실력과 상관없이 알카라스 스윙(100점, `standards_v3.json`)과 비교, 초급 2개·중급/상급 3개. 규칙 문장만 (Claude API는 안 쓰기로 함)
- F5 기록: 분석 이력, 지표별 추이, 이전 스윙과 비교

## 기술 스택
- 앱: React Native (Expo) + TypeScript, react-native-vision-camera, MediaPipe Pose (모바일), expo-sensors, Zustand
- 서버: FastAPI, SQLAlchemy, Alembic, Celery + Redis, PostgreSQL, MinIO(개발) / S3(운영), JWT
- 분석: MediaPipe Pose, OpenCV, NumPy, fastdtw
- 학습: pandas, scikit-learn, LightGBM, SHAP
- 실행 환경: Docker Compose

## 폴더 구조
```
tennis_pose/
├── CLAUDE.md
├── app/                 # React Native (Expo)
│   └── src/
│       ├── screens/     # Home, Camera, Upload, Result, History
│       ├── components/  # SkeletonOverlay, GuideBorder, ScoreCard, DemoPlayer
│       ├── camera/      # poseDetector.ts, setupChecker.ts
│       ├── avatar/      # 모범 자세 재생
│       ├── api/         # 서버 통신
│       ├── store/       # 상태 관리 (Zustand)
│       └── utils/angle.ts  # 각도 계산 (서버와 같은 공식)
├── server/              # FastAPI
│   ├── app/
│   │   ├── main.py
│   │   ├── routers/     # auth, videos, analyses, references
│   │   ├── models/      # SQLAlchemy
│   │   ├── schemas/     # Pydantic
│   │   ├── services/    # 저장소, 피드백 생성(Claude API)
│   │   └── workers/     # Celery 분석 작업
│   └── alembic/
├── analysis/            # 분석 엔진 (서버·학습 공통 패키지)
│   ├── pose_extractor.py, setup_checker.py, swing_detector.py
│   ├── metrics.py, scoring.py, compare.py, feedback.py, renderer.py
│   └── tests/
├── training/            # extract.py → features.py → standards.py → train.py
├── notebooks/           # explore.ipynb
├── data/                # Git에 올리지 않음 (영상·좌표·특징값)
│   └── raw/{실력}/{스트로크}/{사람ID}_{번호}.mp4
└── models/              # standards_v1.json, skill_v1.pkl
```

## 분석 파이프라인 (영상 1개)
1. 관절 추출 (MediaPipe, 33개 관절)
2. 보정: 신뢰도 0.5 미만은 앞뒤 프레임으로 채우고 이동 평균. 왼손잡이는 좌우 반전
3. 스윙 구간: 손목 속도 최대 = 임팩트
4. 지표 계산 (각도·비율)
5. 판정: 목표 수준 범위 안이면 100점, 범위 폭만큼 벗어나면 0점
6. DTW로 기준 스윙과 비교
7. 피드백 문장 생성 (규칙 + Claude API)

## 코드 규칙
- **Python 3.12**: `analysis/`, `server/`, `training/`
- **TypeScript**: `app/` (strict 모드)
- **테스트: pytest** (`analysis/tests/` 등). 새 계산 함수에는 테스트를 같이 만든다.
- 주석·문서·커밋 메시지는 **한국어 OK**. 변수·함수 이름은 영어.
- **각도 공식은 `app/src/utils/angle.ts`와 `analysis/metrics.py`가 반드시 똑같아야 한다.**
  점 A-B-C에서 B의 각도: θ = arccos( (BA·BC) / (|BA||BC|) ), 단위는 도(°).
  한쪽을 바꾸면 다른 쪽도 같이 바꾸고, 같은 입력에 같은 값이 나오는 테스트를 둔다.
- `analysis/`는 서버와 학습이 함께 쓰는 독립 패키지. 서버·DB 코드를 import 하지 않는다.
- 전처리는 학습과 서비스가 같은 코드를 쓴다 (따로 복사하지 않기).
- 비밀 키는 `.env`에만. 코드나 `.env.example`에 진짜 키를 쓰지 않는다.
- `data/` 영상과 `models/*.pkl`은 Git에 올리지 않는다.
- 모델·기준 파일은 `_v1`, `_v2`처럼 버전 번호를 붙인다.
- 작업은 기능 단위로 작게 나눠서 하고, 한 단계씩 실행해 확인한다.

## 자주 쓰는 명령 (Windows PowerShell)
```powershell
py -3.12 -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest
docker compose up -d --build   # 서버 전체 (API http://localhost:8000/docs)
```
