/**
 * 2D 스켈레톤 모범 동작 계산 (그리기와 분리된 순수 함수 — 테스트 가능).
 * 관절 번호와 뼈대 연결은 analysis/landmarks.py 와 같다 (MediaPipe 33개).
 */

export type XY = [number, number];
export type Pose = XY[]; // 33개 관절

export const J = {
  NOSE: 0,
  L_SHOULDER: 11, R_SHOULDER: 12,
  L_ELBOW: 13, R_ELBOW: 14,
  L_WRIST: 15, R_WRIST: 16,
  L_HIP: 23, R_HIP: 24,
  L_KNEE: 25, R_KNEE: 26,
  L_ANKLE: 27, R_ANKLE: 28,
  L_HEEL: 29, R_HEEL: 30,
  L_FOOT: 31, R_FOOT: 32,
} as const;

/** analysis/landmarks.py SKELETON_EDGES 와 같음 (얼굴 생략). */
export const SKELETON_EDGES: [number, number][] = [
  [11, 12],
  [11, 13], [13, 15],
  [12, 14], [14, 16],
  [11, 23], [12, 24],
  [23, 24],
  [23, 25], [25, 27],
  [24, 26], [26, 28],
  [27, 29], [29, 31], [27, 31],
  [28, 30], [30, 32], [28, 32],
];

/** 그릴 관절 (뼈대에 쓰이는 관절 + 코). */
export const DRAWN_JOINTS: number[] = [0, ...new Set(SKELETON_EDGES.flat())];

/** 피드백의 highlight_joint 이름 → 강조할 관절 번호 (치는 팔 쪽). */
export function highlightJoints(name: string | null | undefined, hand: 'right' | 'left' = 'right'): number[] {
  const r = hand === 'right';
  switch (name) {
    case 'knee':
      return [J.L_KNEE, J.R_KNEE];
    case 'elbow':
      return [r ? J.R_ELBOW : J.L_ELBOW];
    case 'shoulder':
      return [J.L_SHOULDER, J.R_SHOULDER];
    case 'wrist':
      return [r ? J.R_WRIST : J.L_WRIST];
    case 'hip':
      return [J.L_HIP, J.R_HIP];
    // 관절별 세부 분석 (analysis/joints.py): hit = 치는 팔, off = 반대 팔, front·back = 앞·뒷다리
    case 'hit_shoulder':
      return [r ? J.R_SHOULDER : J.L_SHOULDER];
    case 'hit_elbow':
      return [r ? J.R_ELBOW : J.L_ELBOW];
    case 'hit_wrist':
      return [r ? J.R_WRIST : J.L_WRIST];
    case 'off_shoulder':
      return [r ? J.L_SHOULDER : J.R_SHOULDER];
    case 'off_elbow':
      return [r ? J.L_ELBOW : J.R_ELBOW];
    case 'front_hip':
      return [r ? J.L_HIP : J.R_HIP];
    case 'back_hip':
      return [r ? J.R_HIP : J.L_HIP];
    case 'front_knee':
      return [r ? J.L_KNEE : J.R_KNEE];
    case 'back_knee':
      return [r ? J.R_KNEE : J.L_KNEE];
    case 'front_ankle':
      return [r ? J.L_ANKLE : J.R_ANKLE];
    case 'back_ankle':
      return [r ? J.R_ANKLE : J.L_ANKLE];
    case 'trunk':
      return [J.L_SHOULDER, J.R_SHOULDER, J.L_HIP, J.R_HIP];
    default:
      return [];
  }
}

export type Box = { minX: number; minY: number; maxX: number; maxY: number };

/** 모든 프레임을 덮는 상자 (NaN·null 무시). 화면 크기를 프레임마다 바꾸지 않으려고 전체로 잡는다. */
export function boundingBox(frames: number[][][]): Box {
  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  for (const f of frames) {
    for (const j of DRAWN_JOINTS) {
      const p = f[j];
      if (!p || !Number.isFinite(p[0]) || !Number.isFinite(p[1])) continue;
      minX = Math.min(minX, p[0]); maxX = Math.max(maxX, p[0]);
      minY = Math.min(minY, p[1]); maxY = Math.max(maxY, p[1]);
    }
  }
  if (!Number.isFinite(minX)) return { minX: -1, minY: -1, maxX: 1, maxY: 1 };
  return { minX, minY, maxX, maxY };
}

/** 정규화 좌표 → 화면 좌표 변환 함수 (비율 유지, 가운데 정렬, 여백 pad). mirror=true 면 좌우 반전. */
export function makeFit(box: Box, width: number, height: number, pad = 16, mirror = false) {
  const bw = Math.max(box.maxX - box.minX, 1e-6);
  const bh = Math.max(box.maxY - box.minY, 1e-6);
  const s = Math.min((width - 2 * pad) / bw, (height - 2 * pad) / bh);
  const ox = (width - bw * s) / 2;
  const oy = (height - bh * s) / 2;
  return (p: number[]): XY => {
    const x = (p[0] - box.minX) * s;
    return [mirror ? width - ox - x : ox + x, oy + (p[1] - box.minY) * s];
  };
}

const BASE_FPS = 30;

/** 한 프레임을 보여 줄 시간(ms). 실제 스윙 시간을 알면 1배속이 실제 속도가 된다. */
export function frameMs(numFrames: number, speed: number, durationSec?: number | null): number {
  const base = durationSec && numFrames > 1 ? (durationSec * 1000) / (numFrames - 1) : 1000 / BASE_FPS;
  return base / speed;
}

/** 0~1 위치 → 프레임 번호. */
export function posToFrame(pos: number, numFrames: number): number {
  if (numFrames <= 0) return 0;
  return Math.min(numFrames - 1, Math.max(0, Math.round(pos * (numFrames - 1))));
}

/** 프레임 번호 → 구간 이름 (백스윙 / 임팩트 / 팔로스루). */
export function phaseName(frame: number, numFrames: number, backswingEndPos: number, impactPos: number): string {
  const b = posToFrame(backswingEndPos, numFrames);
  const i = posToFrame(impactPos, numFrames);
  if (Math.abs(frame - i) <= 1) return '임팩트';
  if (frame <= b) return '백스윙';
  if (frame < i) return '포워드 스윙';
  return '팔로스루';
}
