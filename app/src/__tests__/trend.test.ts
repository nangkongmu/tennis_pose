import type { AnalysisOut, MetricOut, StatPoint } from '../api/types';
import { chartPoints, compareRows, scoreChange } from '../utils/trend';

const pt = (id: number, score: number | null): StatPoint => ({ analysis_id: id, date: '2026-12-13T00:00:00Z', value: null, score });

describe('추이 그래프 좌표', () => {
  it('0점은 아래, 100점은 위, 왼쪽→오른쪽', () => {
    const c = chartPoints([pt(1, 0), pt(2, 100)], 200, 100, 10);
    expect(c[0]).toMatchObject({ x: 10, y: 90, analysisId: 1 });
    expect(c[1]).toMatchObject({ x: 190, y: 10, analysisId: 2 });
  });
  it('점수 없는 건 건너뛰고, 하나면 가운데', () => {
    const c = chartPoints([pt(1, null), pt(2, 50)], 200, 100, 10);
    expect(c).toHaveLength(1);
    expect(c[0]).toMatchObject({ x: 100, y: 50 });
  });
  it('점수 변화', () => {
    expect(scoreChange([pt(1, 60), pt(2, null), pt(3, 75)])).toBe(15);
    expect(scoreChange([pt(1, 60)])).toBeNull();
  });
});

function analysis(total: number, metrics: [string, number, number][]): AnalysisOut {
  return {
    id: 1, video_id: 1, status: 'done', total_score: total, impact_frame: 0, result_video_url: null,
    keypoints_url: null, target_level: null, estimated_level: null, standards_version: null, provisional: null,
    error_message: null, created_at: null, finished_at: null, feedbacks: [], details: null,
    metrics: metrics.map(([code, value, score]): MetricOut => ({ code, phase: 'impact', value, reference: [], score })),
  };
}

describe('두 스윙 비교', () => {
  it('총점과 지표별 변화', () => {
    const rows = compareRows(
      analysis(60, [['knee_flexion', 170, 40], ['elbow_angle', 120, 80]]),
      analysis(72, [['knee_flexion', 150, 90]]),
    );
    expect(rows[0]).toMatchObject({ code: 'total', before: 60, after: 72, diff: 12 });
    expect(rows.find((r) => r.code === 'knee_flexion')).toMatchObject({ before: 40, after: 90, diff: 50, beforeValue: 170, afterValue: 150 });
    expect(rows.find((r) => r.code === 'elbow_angle')).toMatchObject({ after: null, diff: null });
    expect(rows.map((r) => r.code)).toEqual(['total', 'knee_flexion', 'elbow_angle']);
  });
});
