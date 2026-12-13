/** 기록 화면(F5) 계산: 추이 그래프 좌표, 두 스윙 비교 표. 그리기와 분리된 순수 함수. */
import type { AnalysisOut, StatPoint } from '../api/types';
import { METRIC_LABELS } from './labels';

export type ChartPoint = { x: number; y: number; score: number; analysisId: number; date: string };

/**
 * 점수(0~100) 목록을 그래프 좌표로. 점수 없는 분석은 건너뛴다.
 * pad: 위아래·좌우 여백(px). 점이 하나면 가운데에 둔다.
 */
export function chartPoints(points: StatPoint[], width: number, height: number, pad = 12): ChartPoint[] {
  const valid = points.filter((p) => p.score !== null) as (StatPoint & { score: number })[];
  const n = valid.length;
  const innerW = width - pad * 2;
  const innerH = height - pad * 2;
  return valid.map((p, i) => ({
    x: n === 1 ? width / 2 : pad + (innerW * i) / (n - 1),
    y: pad + innerH * (1 - Math.max(0, Math.min(100, p.score)) / 100),
    score: p.score,
    analysisId: p.analysis_id,
    date: p.date,
  }));
}

/** 첫 점수 → 마지막 점수 변화 (점). 점수가 2개 미만이면 null. */
export function scoreChange(points: StatPoint[]): number | null {
  const s = points.map((p) => p.score).filter((v): v is number => v !== null);
  return s.length < 2 ? null : s[s.length - 1] - s[0];
}

export type CompareRow = {
  code: string; // 'total' 또는 지표 코드
  label: string;
  before: number | null; // 점수
  after: number | null;
  beforeValue: number | null; // 지표 값 (각도·비율)
  afterValue: number | null;
  diff: number | null; // 점수 변화
};

/** 두 분석(이전 a, 이번 b)을 총점 + 지표별로 나란히. 지표 순서는 METRIC_LABELS 순서. */
export function compareRows(a: AnalysisOut, b: AnalysisOut): CompareRow[] {
  const diff = (x: number | null, y: number | null) => (x === null || y === null ? null : y - x);
  const rows: CompareRow[] = [{
    code: 'total', label: '총점', before: a.total_score, after: b.total_score,
    beforeValue: null, afterValue: null, diff: diff(a.total_score, b.total_score),
  }];
  const codes = [...new Set([...Object.keys(METRIC_LABELS), ...a.metrics.map((m) => m.code), ...b.metrics.map((m) => m.code)])];
  for (const code of codes) {
    const ma = a.metrics.find((m) => m.code === code);
    const mb = b.metrics.find((m) => m.code === code);
    if (!ma && !mb) continue;
    rows.push({
      code,
      label: METRIC_LABELS[code] ?? code,
      before: ma?.score ?? null,
      after: mb?.score ?? null,
      beforeValue: ma?.value ?? null,
      afterValue: mb?.value ?? null,
      diff: diff(ma?.score ?? null, mb?.score ?? null),
    });
  }
  return rows;
}
