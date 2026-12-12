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
