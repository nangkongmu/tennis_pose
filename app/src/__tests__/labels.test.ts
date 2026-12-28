import { formatValue, levelLabel, metricLabel, scoreColor, scoreColorOnDark, setupWarnings } from '../utils/labels';

describe('labels', () => {
  it('지표 이름', () => {
    expect(metricLabel('knee_flexion')).toBe('무릎 굽힘');
    expect(metricLabel('new_metric')).toBe('new_metric');
    expect(metricLabel('curve_elbow_angle')).toBe('팔꿈치 움직임');
    expect(metricLabel('all')).toBe('총평');
  });
  it('실력 이름', () => {
    expect(levelLabel('intermediate')).toBe('중급');
    expect(levelLabel('pro')).toBe('알카라스(프로)');
    expect(levelLabel(null)).toBe('-');
  });
  it('점수 색', () => {
    expect(scoreColor(90)).toBe('#1E8E3E');
    expect(scoreColor(60)).toBe('#E37400');
    expect(scoreColor(10)).toBe('#D93025');
    expect(scoreColor(null)).toBe('#9AA0A6');
  });
  it('짙은 바탕 점수 색도 같은 점수에서 바뀐다', () => {
    const steps = [null, 0, 49, 50, 79, 80, 100];
    const change = (f: (s: number | null) => string) => steps.slice(1).map((s, i) => f(s) !== f(steps[i]));
    expect(change(scoreColorOnDark)).toEqual(change(scoreColor));
  });
  it('값 표시', () => {
    expect(formatValue('elbow_angle', 152.6)).toBe('153°');
    expect(formatValue('contact_point', 0.4567)).toBe('0.46');
    expect(formatValue('elbow_angle', null)).toBe('-');
  });
});

describe('setupWarnings (F2 업로드 사전 검사)', () => {
  it('실패면 안내 문장', () => {
    const details = { setup_check: { ok: false, warnings: ['옆으로 서 주세요', ''] } };
    expect(setupWarnings(details)).toEqual(['옆으로 서 주세요']);
  });
  it('통과했거나 결과가 없으면 빈 배열', () => {
    expect(setupWarnings({ setup_check: { ok: true, warnings: [] } })).toEqual([]);
    expect(setupWarnings({})).toEqual([]);
    expect(setupWarnings(null)).toEqual([]);
  });
});
