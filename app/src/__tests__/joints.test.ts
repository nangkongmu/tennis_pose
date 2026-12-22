import type { JointCell } from '../api/types';
import { J, highlightJoints } from '../avatar/skeleton';
import { jointStatus, jointValueText, jointsOf } from '../utils/joints';

const cell = (c: Partial<JointCell>): JointCell => ({ value: 120.4, min: 130, max: 150.2, status: 'slight', direction: 'low', ...c });

describe('관절별 세부 분석', () => {
  it('예전 분석 결과에는 관절 목록이 없다', () => {
    expect(jointsOf(null)).toEqual([]);
    expect(jointsOf({ hand: 'right' })).toEqual([]);
    expect(jointsOf({ joints: [{ code: 'trunk' }] })).toHaveLength(1);
  });
  it('상태 글자', () => {
    expect(jointStatus(cell({})).label).toBe('조금 달라요');
    expect(jointStatus(cell({ status: 'ok' })).label).toBe('비슷해요');
    expect(jointStatus(cell({ value: null, status: 'unknown' })).label).toBe('잘 안 보여요');
    expect(jointStatus(cell({ status: 'unknown' })).label).toBe('기준 없음');
  });
  it('각도 글자', () => {
    expect(jointValueText(cell({}))).toBe('내 각도 120° · 기준 130~150°');
    expect(jointValueText(cell({ value: null, min: null, max: null }))).toBe('내 각도 - · 기준 -');
  });
  it('누른 관절 하나만 강조, 왼손잡이는 반대쪽', () => {
    expect(highlightJoints('front_knee')).toEqual([J.L_KNEE]);
    expect(highlightJoints('back_ankle')).toEqual([J.R_ANKLE]);
    expect(highlightJoints('hit_wrist', 'left')).toEqual([J.L_WRIST]);
    expect(highlightJoints('trunk')).toHaveLength(4);
  });
});
