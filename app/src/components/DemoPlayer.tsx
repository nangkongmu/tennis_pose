/** 2D 스켈레톤 모범 동작 재생. highlight 관절은 빨갛게 크게 그린다. */
import { useEffect, useMemo, useState } from 'react';
import { Pressable, StyleSheet, Text, View, useWindowDimensions } from 'react-native';
import Svg, { Circle, Line } from 'react-native-svg';

import type { ReferenceMotion } from '../api/types';
import {
  DRAWN_JOINTS,
  SKELETON_EDGES,
  boundingBox,
  highlightJoints,
  makeFit,
  phaseName,
  posToFrame,
} from '../avatar/skeleton';
import { C } from './ui';

const SPEEDS = [1, 0.5, 0.25];
const BASE_FPS = 30;

export default function DemoPlayer({ motion, highlight, hand = 'right' }: {
  motion: ReferenceMotion;
  highlight?: string | null;
  hand?: 'right' | 'left';
}) {
  const { width: screenW } = useWindowDimensions();
  const width = Math.min(screenW - 64, 420);
  const height = width * 1.1;
  const n = motion.pose.length;
  const impact = posToFrame(motion.impact_pos, n);

  const [frame, setFrame] = useState(0);
  const [playing, setPlaying] = useState(true);
  const [speedIdx, setSpeedIdx] = useState(1);

  // 기준 스윙은 오른손잡이. 왼손잡이 사용자에겐 좌우 반전해서 보여준다.
  const fit = useMemo(
    () => makeFit(boundingBox(motion.pose), width, height, 16, hand === 'left'),
    [motion.pose, width, height, hand],
  );
  const hl = useMemo(() => new Set(highlightJoints(highlight, 'right')), [highlight]);

  useEffect(() => {
    if (!playing) return;
    const ms = 1000 / (BASE_FPS * SPEEDS[speedIdx]);
    const id = setInterval(() => setFrame((f) => (f + 1) % n), ms);
    return () => clearInterval(id);
  }, [playing, speedIdx, n]);

  const pts = motion.pose[frame].map((p) => fit(p));
  const ok = (j: number) => Number.isFinite(pts[j]?.[0]) && Number.isFinite(pts[j]?.[1]);
  const curve = (name: string) => motion.curves[name]?.[frame];
  const knee = curve('knee_angle');
  const elbow = curve('elbow_angle');

  return (
    <View style={styles.wrap}>
      <Svg width={width} height={height} style={styles.svg}>
        {SKELETON_EDGES.filter(([a, b]) => ok(a) && ok(b)).map(([a, b]) => (
          <Line key={`${a}-${b}`} x1={pts[a][0]} y1={pts[a][1]} x2={pts[b][0]} y2={pts[b][1]}
            stroke={hl.has(a) && hl.has(b) ? C.danger : '#4285F4'} strokeWidth={5} strokeLinecap="round" />
        ))}
        {DRAWN_JOINTS.filter(ok).map((j) => (
          <Circle key={j} cx={pts[j][0]} cy={pts[j][1]} r={hl.has(j) ? 10 : j === 0 ? 14 : 5}
            fill={hl.has(j) ? C.danger : j === 0 ? '#C6DAFC' : '#174EA6'} />
        ))}
      </Svg>
      <Text style={[styles.phase, frame === impact && { color: C.danger }]}>
        {phaseName(frame, n, motion.backswing_end_pos, motion.impact_pos)}
        {'  '}
        {knee !== undefined ? `무릎 ${Math.round(knee)}°` : ''}
        {elbow !== undefined ? `  팔꿈치 ${Math.round(elbow)}°` : ''}
      </Text>
      <View style={styles.row}>
        <Small title={playing ? '⏸ 멈춤' : '▶ 재생'} onPress={() => setPlaying(!playing)} />
        <Small title={`속도 ${SPEEDS[speedIdx]}x`} onPress={() => setSpeedIdx((speedIdx + 1) % SPEEDS.length)} />
        <Small title="임팩트로" onPress={() => { setPlaying(false); setFrame(impact); }} />
      </View>
      {!playing ? (
        <View style={styles.row}>
          <Small title="◀ 한 칸" onPress={() => setFrame((f) => (f - 1 + n) % n)} />
          <Small title="한 칸 ▶" onPress={() => setFrame((f) => (f + 1) % n)} />
        </View>
      ) : null}
    </View>
  );
}

function Small({ title, onPress }: { title: string; onPress: () => void }) {
  return (
    <Pressable onPress={onPress} style={styles.small}>
      <Text style={styles.smallText}>{title}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  wrap: { alignItems: 'center', gap: 8 },
  svg: { backgroundColor: '#F1F3F4', borderRadius: 12 },
  phase: { fontSize: 15, fontWeight: '600', color: C.text },
  row: { flexDirection: 'row', gap: 8 },
  small: { borderWidth: 1, borderColor: C.primary, borderRadius: 16, paddingHorizontal: 12, paddingVertical: 6 },
  smallText: { color: C.primary, fontSize: 14 },
});
