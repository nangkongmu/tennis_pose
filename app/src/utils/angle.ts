/**
 * 각도 계산 — analysis/metrics.py 의 angle_3pt 와 반드시 같은 공식 (CLAUDE.md).
 * 점 A-B-C에서 B의 각도: θ = arccos( (BA·BC) / (|BA||BC|) ), 단위 도(°).
 * 공통 테스트 값: analysis/tests/angle_cases.json
 */

export type Point = { x: number; y: number };

/** 길이가 0인 변이 있으면 NaN. */
export function angle3pt(a: Point, b: Point, c: Point): number {
  const bax = a.x - b.x;
  const bay = a.y - b.y;
  const bcx = c.x - b.x;
  const bcy = c.y - b.y;
  const norm = Math.hypot(bax, bay) * Math.hypot(bcx, bcy);
  if (norm === 0) return NaN;
  const cos = Math.min(1, Math.max(-1, (bax * bcx + bay * bcy) / norm));
  return (Math.acos(cos) * 180) / Math.PI;
}
