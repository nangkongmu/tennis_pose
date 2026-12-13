import type { SetupCheckOut } from '../api/types';
import {
  type Accel,
  allOk,
  buildGuide,
  firstMessage,
  phoneTilt,
  pickPictureSize,
  shakiness,
} from '../camera/setupChecker';

const goodPose: SetupCheckOut = {
  person: true,
  ok: true,
  checks: [
    { code: 'full_body', ok: true, value: 0.9, message: '' },
    { code: 'side_view', ok: true, value: 0.1, message: '' },
    { code: 'distance', ok: true, value: 0.65, message: '' },
  ],
  image_size: [360, 640],
  landmarks: null,
};
const upright = { x: 0, y: -1, z: 0 };

function still(n = 20, jitter = 0): Accel[] {
  return Array.from({ length: n }, (_, i) => ({ x: 0, y: -1 + (i % 2 ? jitter : -jitter), z: 0, t: i * 50 }));
}

describe('폰 기울기', () => {
  it('똑바로 세우면 0°', () => {
    expect(phoneTilt(upright)).toEqual({ roll: 0, pitch: 0 });
  });
  it('좌우로 10° 기울이면 roll 10°', () => {
    const r = (10 * Math.PI) / 180;
    expect(phoneTilt({ x: Math.sin(r), y: Math.cos(r), z: 0 }).roll).toBeCloseTo(10, 5);
  });
  it('뒤로 8° 젖히면 pitch 8°', () => {
    const r = (8 * Math.PI) / 180;
    expect(phoneTilt({ x: 0, y: -Math.cos(r), z: Math.sin(r) }).pitch).toBeCloseTo(8, 5);
  });
});

describe('흔들림', () => {
  it('가만히 있으면 0, 흔들면 커짐', () => {
    expect(shakiness(still(), 1000)).toBeCloseTo(0, 6);
    expect(shakiness(still(20, 0.1), 1000)!).toBeGreaterThan(0.05);
  });
  it('표본이 적으면 null', () => {
    expect(shakiness(still(3), 100)).toBeNull();
  });
});

describe('가이드 목록', () => {
  it('모두 통과', () => {
    const items = buildGuide(goodPose, 500, upright, 0.001);
    expect(allOk(items)).toBe(true);
    expect(firstMessage(items)).toBeNull();
  });
  it('서버 판정이 오래되면 실패', () => {
    expect(allOk(buildGuide(goodPose, 5000, upright, 0.001))).toBe(false);
  });
  it('폰 문제를 먼저 안내', () => {
    const bad = { ...goodPose, ok: false, checks: [{ code: 'side_view', ok: false, value: 0.5, message: '옆으로 서 주세요' }] };
    const tilted = { x: 0.3, y: -0.95, z: 0 };
    expect(firstMessage(buildGuide(bad, 0, tilted, 0.001))).toBe('폰을 똑바로 세워 주세요');
    expect(firstMessage(buildGuide(bad, 0, upright, 0.1))).toBe('폰을 고정해 주세요');
    expect(firstMessage(buildGuide(bad, 0, upright, 0.001))).toBe('사람을 찾는 중이에요');
  });
});

describe('사진 크기 고르기', () => {
  it('짧은 변이 480에 가까운 것', () => {
    expect(pickPictureSize(['4032x3024', '1920x1080', '640x480', '320x240'])).toBe('640x480');
    expect(pickPictureSize(['4032x3024', '1280x720'])).toBe('1280x720');
    expect(pickPictureSize(['Photo'])).toBeUndefined();
  });
});
