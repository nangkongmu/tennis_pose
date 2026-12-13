/**
 * 실시간 촬영 가이드(F1)의 판정 규칙. 그리기와 분리된 순수 함수라 테스트할 수 있다.
 *
 * | 항목      | 판단 기준                             | 어디서 보나                         |
 * |-----------|---------------------------------------|-------------------------------------|
 * | 전신 노출 | 머리·양 발목 신뢰도 0.6 이상          | 서버 (analysis/setup_checker.py)    |
 * | 측면 촬영 | 어깨 가로 간격 ÷ 몸통 길이 < 0.3      | 서버                                |
 * | 거리      | 사람 키가 화면 높이의 50~80%          | 서버                                |
 * | 폰 수평   | 기울기 ±5° 이내                       | 폰 가속도 센서 (여기)               |
 * | 폰 고정   | 흔들림이 기준값 이하                  | 폰 가속도 센서 (여기)               |
 */
import type { SetupCheckOut } from '../api/types';

/** 좌우 기울기 한계 (기획서 ±5°). */
export const ROLL_MAX_DEG = 5;
/** 앞뒤 기울기 한계. 삼각대에 꽂으면 살짝 뒤로 젖혀지기 쉬워서 조금 넉넉하게. */
export const PITCH_MAX_DEG = 10;
/** 흔들림 기준: 최근 1초 가속도 크기의 표준편차 (단위 g). 폰을 세워 두면 보통 0.005 아래. */
export const SHAKE_MAX_G = 0.02;
/** 흔들림을 볼 시간 (ms). */
export const SHAKE_WINDOW_MS = 1000;
/** 서버 판정이 이보다 오래되면 무효 (ms). */
export const POSE_RESULT_MAX_AGE_MS = 3000;

export type Accel = { x: number; y: number; z: number; t: number };

export type GuideItem = {
  code: 'full_body' | 'side_view' | 'distance' | 'level' | 'steady';
  label: string;
  ok: boolean;
  message: string;
};

const RAD = 180 / Math.PI;

/**
 * 중력 방향으로 폰 기울기 계산. 폰을 세로로 똑바로 세우면 중력이 y축 방향이라 둘 다 0°.
 * roll: 좌우로 돌아간 각도, pitch: 앞뒤로 젖혀진 각도. 위아래가 뒤집혀도 같은 값.
 */
export function phoneTilt(a: { x: number; y: number; z: number }): { roll: number; pitch: number } {
  const roll = Math.atan2(Math.abs(a.x), Math.abs(a.y)) * RAD;
  const pitch = Math.atan2(Math.abs(a.z), Math.hypot(a.x, a.y)) * RAD;
  return { roll, pitch };
}

/** 최근 windowMs 동안 가속도 크기의 표준편차 (흔들림 정도). 표본이 5개 미만이면 null. */
export function shakiness(samples: Accel[], now: number, windowMs = SHAKE_WINDOW_MS): number | null {
  const recent = samples.filter((s) => now - s.t <= windowMs);
  if (recent.length < 5) return null;
  const mags = recent.map((s) => Math.hypot(s.x, s.y, s.z));
  const mean = mags.reduce((a, b) => a + b, 0) / mags.length;
  const variance = mags.reduce((a, b) => a + (b - mean) ** 2, 0) / mags.length;
  return Math.sqrt(variance);
}

const POSE_LABELS: Record<string, string> = {
  full_body: '전신',
  side_view: '측면',
  distance: '거리',
};

/**
 * 5가지 조건을 한 목록으로. pose 는 서버 판정(없거나 오래되면 실패), accel 은 최근 센서 값.
 */
export function buildGuide(
  pose: SetupCheckOut | null,
  poseAgeMs: number,
  latest: { x: number; y: number; z: number } | null,
  shake: number | null,
): GuideItem[] {
  const items: GuideItem[] = [];
  const fresh = pose !== null && poseAgeMs <= POSE_RESULT_MAX_AGE_MS;
  for (const code of ['full_body', 'side_view', 'distance'] as const) {
    const c = fresh ? pose.checks.find((x) => x.code === code) : undefined;
    items.push({
      code,
      label: POSE_LABELS[code],
      ok: c?.ok ?? false,
      message: c ? c.message : '사람을 찾는 중이에요',
    });
  }

  const tilt = latest ? phoneTilt(latest) : null;
  const levelOk = tilt !== null && tilt.roll <= ROLL_MAX_DEG && tilt.pitch <= PITCH_MAX_DEG;
  items.push({ code: 'level', label: '수평', ok: levelOk, message: levelOk ? '' : '폰을 똑바로 세워 주세요' });

  const steadyOk = shake !== null && shake <= SHAKE_MAX_G;
  items.push({ code: 'steady', label: '고정', ok: steadyOk, message: steadyOk ? '' : '폰을 고정해 주세요' });
  return items;
}

/** 모두 통과했나. */
export function allOk(items: GuideItem[]): boolean {
  return items.length > 0 && items.every((i) => i.ok);
}

/**
 * 지금 들려줄 안내 한 문장. 폰 문제(수평·고정)를 먼저 — 폰이 흔들리면 사람 판정도 틀리기 때문.
 */
export function firstMessage(items: GuideItem[]): string | null {
  const order: GuideItem['code'][] = ['level', 'steady', 'full_body', 'distance', 'side_view'];
  for (const code of order) {
    const it = items.find((i) => i.code === code);
    if (it && !it.ok && it.message) return it.message;
  }
  return null;
}

/** 녹화 영상과 같이 서버에 남길 촬영 조건 요약 (videos.setup_check). */
export function setupSummary(pose: SetupCheckOut | null, items: GuideItem[]): Record<string, unknown> {
  return {
    ok: allOk(items),
    checks: items.map(({ code, ok }) => ({ code, ok })),
    pose: pose ? pose.checks : null,
  };
}

/**
 * 검사용 사진 크기 고르기: 짧은 변이 480에 가장 가까운 크기 (작을수록 빨리 찍고 빨리 보냄).
 * sizes 는 "640x480" 모양. 고를 게 없으면 undefined (카메라 기본값).
 */
export function pickPictureSize(sizes: string[], target = 480): string | undefined {
  let best: string | undefined;
  let bestDiff = Infinity;
  for (const s of sizes) {
    const m = /^(\d+)x(\d+)$/.exec(s);
    if (!m) continue;
    const short = Math.min(Number(m[1]), Number(m[2]));
    const diff = Math.abs(short - target) + (short < target ? 0.5 : 0); // 같으면 큰 쪽
    if (diff < bestDiff) {
      bestDiff = diff;
      best = s;
    }
  }
  return best;
}
