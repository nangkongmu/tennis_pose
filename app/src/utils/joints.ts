/** 관절별 세부 분석 (analysis/joints.py 결과) 표시용 순수 함수. */
import type { JointCell, JointOut, JointPhase } from '../api/types';

export const JOINT_PHASES: { code: JointPhase; label: string }[] = [
  { code: 'backswing', label: '백스윙' },
  { code: 'impact', label: '임팩트' },
  { code: 'follow_through', label: '팔로스루' },
];

/** 결과에서 관절 목록을 꺼낸다. 이 기능이 생기기 전에 분석한 결과면 빈 배열. */
export function jointsOf(details: Record<string, unknown> | null | undefined): JointOut[] {
  return Array.isArray(details?.joints) ? (details.joints as JointOut[]) : [];
}

/** 관절 한 칸의 상태 글자와 색. */
export function jointStatus(cell: JointCell): { label: string; color: string } {
  if (cell.value === null) return { label: '잘 안 보여요', color: '#9AA0A6' };
  switch (cell.status) {
    case 'ok':
      return { label: '비슷해요', color: '#1E8E3E' };
    case 'slight':
      return { label: '조금 달라요', color: '#E37400' };
    case 'big':
      return { label: '많이 달라요', color: '#D93025' };
    default:
      return { label: '기준 없음', color: '#9AA0A6' };
  }
}

/** "내 각도 120° · 기준 130~150°" */
export function jointValueText(cell: JointCell): string {
  const mine = cell.value === null ? '-' : `${Math.round(cell.value)}°`;
  const ref = cell.min === null || cell.max === null ? '-' : `${Math.round(cell.min)}~${Math.round(cell.max)}°`;
  return `내 각도 ${mine} · 기준 ${ref}`;
}
