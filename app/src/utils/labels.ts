/** 화면에 보이는 한국어 이름과 색. */
import type { AnalysisStatus, Level } from '../api/types';

export const METRIC_LABELS: Record<string, string> = {
  knee_flexion: '무릎 굽힘',
  elbow_angle: '팔꿈치 각도',
  shoulder_rotation: '어깨 회전',
  contact_point: '타점',
  follow_through: '팔로스루',
};

/** 지표 값의 단위 (각도는 °, 나머지는 몸 크기 대비 비율). */
export const METRIC_UNITS: Record<string, string> = {
  knee_flexion: '°',
  elbow_angle: '°',
  shoulder_rotation: '°',
  contact_point: '',
  follow_through: '',
};

export const LEVEL_LABELS: Record<Level, string> = {
  beginner: '초급',
  intermediate: '중급',
  advanced: '상급',
};

export const STATUS_LABELS: Record<AnalysisStatus, string> = {
  queued: '분석 대기 중',
  processing: '분석 중',
  done: '완료',
  failed: '실패',
};

/** 점수 지표가 아닌 피드백 제목 (칭찬 한마디, 상급의 기준 스윙 비교). */
const FEEDBACK_LABELS: Record<string, string> = {
  all: '총평',
  curve_knee_angle: '무릎 움직임',
  curve_elbow_angle: '팔꿈치 움직임',
  curve_shoulder_rotation: '어깨 움직임',
};

export function metricLabel(code: string): string {
  return METRIC_LABELS[code] ?? FEEDBACK_LABELS[code] ?? code;
}

export function levelLabel(level: string | null | undefined): string {
  if (level === 'pro') return '알카라스(프로)'; // 채점 기준 v3. 사용자가 고르는 실력에는 없다
  return level && level in LEVEL_LABELS ? LEVEL_LABELS[level as Level] : '-';
}

/** 점수 색: 80 이상 초록, 50 이상 주황, 나머지 빨강. 점수 없으면 회색. */
export function scoreColor(score: number | null | undefined): string {
  if (score === null || score === undefined) return '#9AA0A6';
  if (score >= 80) return '#1E8E3E';
  if (score >= 50) return '#E37400';
  return '#D93025';
}

/** 짙은 초록 바탕 위의 점수 색. 나누는 기준은 scoreColor 와 같다. */
export function scoreColorOnDark(score: number | null | undefined): string {
  if (score === null || score === undefined) return '#C4D6CB';
  if (score >= 80) return '#DDF247';
  if (score >= 50) return '#FFB454';
  return '#FF8A78';
}

export function formatValue(code: string, value: number | null): string {
  if (value === null) return '-';
  const unit = METRIC_UNITS[code] ?? '';
  return unit === '°' ? `${Math.round(value)}°` : value.toFixed(2);
}

export function formatDate(iso: string | null): string {
  if (!iso) return '';
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getMonth() + 1}/${d.getDate()} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

/**
 * F2 업로드 사전 검사 경고 문장. 서버가 영상 앞부분 1초로 본 결과(details.setup_check)에서 꺼낸다.
 * 통과했거나 결과가 없으면 빈 배열.
 */
export function setupWarnings(details: Record<string, unknown> | null | undefined): string[] {
  const sc = details?.setup_check as { ok?: boolean; warnings?: unknown } | undefined;
  if (!sc || sc.ok !== false || !Array.isArray(sc.warnings)) return [];
  return sc.warnings.filter((w): w is string => typeof w === 'string' && w.length > 0);
}
