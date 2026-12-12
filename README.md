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
