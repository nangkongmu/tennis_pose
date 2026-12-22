import {
  DRAWN_JOINTS,
  SKELETON_EDGES,
  boundingBox,
  frameMs,
  highlightJoints,
  makeFit,
  phaseName,
  posToFrame,
} from '../avatar/skeleton';

function pose(fill: (j: number) => [number, number]): number[][] {
  return Array.from({ length: 33 }, (_, j) => fill(j));
}

describe('skeleton', () => {
  it('뼈대는 0~32 관절만 쓴다', () => {
    for (const [a, b] of SKELETON_EDGES) {
      expect(a).toBeGreaterThanOrEqual(0);
      expect(b).toBeLessThan(33);
    }
    expect(DRAWN_JOINTS).toContain(0);
  });

  it('boundingBox 는 NaN·null 을 무시하고 모든 프레임을 덮는다', () => {
    const f1 = pose(() => [0, 0]);
    f1[11] = [-1, -2];
    const f2 = pose(() => [0, 0]);
    f2[28] = [3, 4];
    f2[12] = [NaN, 100];
    const box = boundingBox([f1, f2]);
    expect(box).toEqual({ minX: -1, minY: -2, maxX: 3, maxY: 4 });
  });

  it('boundingBox 는 빈 데이터에 기본 상자를 준다', () => {
    expect(boundingBox([])).toEqual({ minX: -1, minY: -1, maxX: 1, maxY: 1 });
  });

  it('makeFit 은 비율을 유지하고 가운데 정렬한다', () => {
    const fit = makeFit({ minX: 0, minY: 0, maxX: 1, maxY: 2 }, 200, 200, 0);
    // 높이 2 → 200px, 배율 100. 가로 1 → 100px, 왼쪽 여백 50
    expect(fit([0, 0])).toEqual([50, 0]);
    expect(fit([1, 2])).toEqual([150, 200]);
  });

  it('makeFit mirror 는 좌우를 뒤집는다', () => {
    const fit = makeFit({ minX: 0, minY: 0, maxX: 1, maxY: 2 }, 200, 200, 0, true);
    expect(fit([0, 0])).toEqual([150, 0]);
    expect(fit([1, 2])).toEqual([50, 200]);
  });

  it('posToFrame 은 0~1 위치를 프레임 범위 안으로', () => {
    expect(posToFrame(0, 60)).toBe(0);
    expect(posToFrame(1, 60)).toBe(59);
    expect(posToFrame(0.564, 60)).toBe(33);
    expect(posToFrame(2, 60)).toBe(59);
    expect(posToFrame(0.5, 0)).toBe(0);
  });

  it('phaseName 은 구간 이름을 준다', () => {
    // 60프레임, 백스윙 끝 0.462(27), 임팩트 0.564(33)
    expect(phaseName(5, 60, 0.462, 0.564)).toBe('백스윙');
    expect(phaseName(30, 60, 0.462, 0.564)).toBe('포워드 스윙');
    expect(phaseName(33, 60, 0.462, 0.564)).toBe('임팩트');
    expect(phaseName(50, 60, 0.462, 0.564)).toBe('팔로스루');
  });

  it('highlightJoints 는 치는 손 쪽 관절을 고른다', () => {
    expect(highlightJoints('elbow', 'right')).toEqual([14]);
    expect(highlightJoints('elbow', 'left')).toEqual([13]);
    expect(highlightJoints('knee')).toEqual([25, 26]);
    expect(highlightJoints(null)).toEqual([]);
    expect(highlightJoints('unknown')).toEqual([]);
  });

  it('frameMs 는 실제 스윙 시간을 알면 1배속을 실제 속도로 맞춘다', () => {
    expect(frameMs(61, 1, 1.2)).toBeCloseTo(20);
    expect(frameMs(61, 0.5, 1.2)).toBeCloseTo(40);
    expect(frameMs(60, 1)).toBeCloseTo(1000 / 30);
  });
});
