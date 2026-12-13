# 테니스 코치 앱 (Expo)

로그인 → 영상 올리기 → 분석 결과(점수·피드백·스켈레톤 영상) → 2D 모범 동작.
Expo Go 앱으로 바로 돌릴 수 있게 만들었다 (카메라 촬영 기능은 다음 단계, 개발 빌드 필요).

## 폰에서 실행 (Windows cmd, 폰은 USB 연결)

1. 서버 켜기 (저장소 폴더에서): `docker compose up -d`
2. 폰에 **Expo Go** 앱 설치 (Play 스토어)
3. 앱 폴더로 가서 처음 한 번만 설치:
   ```
   cd app
   npm install
   ```
4. 실행 (adb reverse 3개 + Expo 시작을 한 번에):
   ```
   npm run phone
   ```
   폰에서 Expo Go 가 열리며 앱이 뜬다.

`adb reverse` 덕분에 폰의 `localhost:8000`(API), `localhost:9000`(영상 저장소), `localhost:8081`(앱 코드)이 PC로 이어진다.
그래서 `.env` 의 `S3_PUBLIC_ENDPOINT_URL` 은 기본값 `http://localhost:9000` 그대로 두면 된다.
USB를 뺐다 꽂으면 `npm run phone` 을 다시 한다.

## 그 밖의 명령

```
npm test           # 테스트 (각도 공식이 서버와 같은지 포함)
npm run typecheck  # 타입 검사
```

## 폴더

- `App.tsx` 화면 전환 (stack 맨 위 화면을 그림)
- `src/screens/` Login, Home, Upload, Result, History, Demo
- `src/components/` DemoPlayer(모범 동작), ScoreCard, ui
- `src/avatar/` 스켈레톤 계산(skeleton.ts), 기준 스윙 불러오기
- `src/api/` 서버 통신, 응답 타입 (server/app/schemas 와 맞춤)
- `src/store/` Zustand (토큰·서버 주소·화면)
- `src/utils/angle.ts` 각도 공식 (analysis/metrics.py 와 같아야 함)
