/** 각도 공식이 analysis/metrics.py 와 같은 값을 내는지 (공통 테스트 값 사용). */
import cases from '../../../analysis/tests/angle_cases.json';
import { angle3pt } from '../utils/angle';

type Case = { a: number[]; b: number[]; c: number[]; expected: number | null };

describe('angle3pt', () => {
  it.each(cases.cases as Case[])('%j', ({ a, b, c, expected }) => {
    const v = angle3pt({ x: a[0], y: a[1] }, { x: b[0], y: b[1] }, { x: c[0], y: c[1] });
    if (expected === null) expect(v).toBeNaN();
    else expect(v).toBeCloseTo(expected, 6);
  });
});
