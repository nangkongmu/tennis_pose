# 테니스 코치 앱 (Expo)

로그인 → 촬영 가이드로 찍기(또는 영상 올리기) → 분석 결과(점수·피드백·스켈레톤 영상) → 2D 모범 동작 → 기록·점수 변화·두 스윙 비교.
모두 **Expo Go** 앱으로 돌아간다 (개발 빌드 필요 없음).

## 촬영 가이드 (F1) 동작 방식

- 카메라 화면을 0.7초마다 작은 사진으로 찍어 서버(`POST /api/v1/setup-check`)로 보낸다.
  서버가 MediaPipe로 관절을 찾아 **전신·측면·거리**를 판정한다 (`analysis/setup_checker.py`).
- 폰 가속도 센서로 **수평(좌우 ±5°, 앞뒤 ±10°)·흔들림**을 본다 (`src/camera/setupChecker.ts`).
- 5가지가 다 맞으면 테두리가 초록색 → 3초 카운트다운 → 5초 자동 녹화 → 바로 분석.
- 멀리 서 있어도 알 수 있게 안내를 소리로 읽어 준다. 화면 아래 작은 글씨는 기울기·흔들림 숫자(기준 조정용).
- 왜 폰 안에서 MediaPipe를 안 돌리나: 폰에서 직접 돌리려면 vision-camera + 네이티브 모듈이라 Expo Go로 안 되고
  개발 빌드(Android Studio 설치)가 필요하다. 지금은 서버 판정으로 충분히 빠르다(사진 1장 약 0.02초 + 전송).

## 폰에서 실행 (Windows cmd, 폰은 USB 연결)

1. 서버 켜기 (저장소 폴더에서): `docker compose up -d --build`  (서버 코드가 바뀌면 `--build`)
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
- `src/screens/` Login, Home, Camera(촬영 가이드), Upload, Result, History(기록·추이), Compare(두 스윙 비교), Demo
- `src/camera/setupChecker.ts` 촬영 조건(수평·흔들림) 판정
- `src/utils/trend.ts` 추이 그래프 좌표, 비교 표
- `src/theme.ts` 앱 전체 색과 제목 글꼴 (색을 바꾸려면 여기만 고치면 됨)
- `src/components/` DemoPlayer(모범 동작), ScoreCard, ui(버튼·카드·화면 틀), art(선수·공·코트 그림), Icon
- `src/avatar/` 스켈레톤 계산(skeleton.ts), 기준 스윙 불러오기
- `src/api/` 서버 통신, 응답 타입 (server/app/schemas 와 맞춤)
- `src/store/` Zustand (토큰·서버 주소·화면)
- `src/utils/angle.ts` 각도 공식 (analysis/metrics.py 와 같아야 함)
