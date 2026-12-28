/** 2D 스켈레톤 모범 동작 재생. highlight 관절은 빨갛게 크게 그린다. 짙은 초록 바탕 위에 놓는다. */
import { useEffect, useMemo, useState } from 'react';
import { Pressable, StyleSheet, Text, View, useWindowDimensions } from 'react-native';
import Svg, { Circle, Line, Rect } from 'react-native-svg';

import type { ReferenceMotion } from '../api/types';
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
import Icon, { type IconName } from './Icon';
import { C, Chips, DISPLAY } from './ui';

const SPEEDS = [1, 0.5, 0.25];

type Props = { motion: ReferenceMotion; highlight?: string | null; hand?: 'right' | 'left' };

/** 뒤에서 본 동작도 있으면 '옆에서 / 뒤에서'를 골라 볼 수 있다. */
export default function DemoPlayer({ motion, ...rest }: Props) {
  const [view, setView] = useState<'side' | 'back'>('side');
  if (!motion.back) return <Player motion={motion} {...rest} />;
  return (
    <View style={styles.wrap}>
      <Chips dark options={[['side', '옆에서'], ['back', '뒤에서']]} value={view} onChange={setView} />
      <Player key={view} motion={view === 'back' ? motion.back : motion} {...rest} />
      {view === 'back' ? <Text style={styles.note}>보기용이에요. 점수는 옆모습으로 매겨요.</Text> : null}
    </View>
  );
}

function Player({ motion, highlight, hand = 'right' }: Props) {
  const { width: screenW } = useWindowDimensions();
  const width = Math.min(screenW - 32, 420);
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
    const ms = frameMs(n, SPEEDS[speedIdx], motion.duration_sec);
    const id = setInterval(() => setFrame((f) => (f + 1) % n), ms);
    return () => clearInterval(id);
  }, [playing, speedIdx, n, motion.duration_sec]);

  const pts = motion.pose[frame].map((p) => fit(p));
  const ok = (j: number) => Number.isFinite(pts[j]?.[0]) && Number.isFinite(pts[j]?.[1]);
  const curve = (name: string) => motion.curves[name]?.[frame];
  const knee = curve('knee_angle');
  const elbow = curve('elbow_angle');

  const floor = height - 34;
  return (
    <View style={styles.wrap}>
      <Svg width={width} height={height} style={styles.svg}>
        <Rect width={width} height={height} fill={C.forestDark} />
        <Rect y={floor} width={width} height={34} fill={C.clay} />
        <Rect y={floor} width={width} height={4} fill={C.white} />
        {SKELETON_EDGES.filter(([a, b]) => ok(a) && ok(b)).map(([a, b]) => (
          <Line key={`${a}-${b}`} x1={pts[a][0]} y1={pts[a][1]} x2={pts[b][0]} y2={pts[b][1]}
            stroke={hl.has(a) && hl.has(b) ? C.mark : C.white} strokeWidth={8} strokeLinecap="round" />
        ))}
        {DRAWN_JOINTS.filter(ok).map((j) => (
          <Circle key={j} cx={pts[j][0]} cy={pts[j][1]} r={hl.has(j) ? 12 : j === 0 ? 17 : 5}
            fill={hl.has(j) ? C.mark : j === 0 ? C.white : C.ball}
            stroke={hl.has(j) ? C.white : 'none'} strokeWidth={hl.has(j) ? 3 : 0} />
        ))}
      </Svg>
      <View style={styles.info}>
        <Text style={[styles.phase, frame === impact && { color: C.ball }]}>
          {phaseName(frame, n, motion.backswing_end_pos, motion.impact_pos)}
        </Text>
        {knee !== undefined ? <Angle label="무릎" deg={knee} /> : null}
        {elbow !== undefined ? <Angle label="팔꿈치" deg={elbow} /> : null}
      </View>
      <View style={styles.controls}>
        <Control icon="back" label="한 칸 뒤로" onPress={() => { setPlaying(false); setFrame((f) => (f - 1 + n) % n); }} />
        <Control icon={playing ? 'pause' : 'play'} label={playing ? '멈춤' : '재생'} main onPress={() => setPlaying(!playing)} />
        <Control icon="next" label="한 칸 앞으로" onPress={() => { setPlaying(false); setFrame((f) => (f + 1) % n); }} />
        <View style={{ flex: 1 }} />
        <Small title={`${SPEEDS[speedIdx]}배속`} onPress={() => setSpeedIdx((speedIdx + 1) % SPEEDS.length)} />
        <Small title="임팩트" onPress={() => { setPlaying(false); setFrame(impact); }} />
      </View>
    </View>
  );
}

function Angle({ label, deg }: { label: string; deg: number }) {
  return (
    <View style={styles.angle}>
      <Text style={styles.angleLabel}>{label}</Text>
      <Text style={styles.angleNum}>{Math.round(deg)}°</Text>
    </View>
  );
}

function Control({ icon, label, onPress, main = false }: { icon: IconName; label: string; onPress: () => void; main?: boolean }) {
  return (
    <Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel={label}
      style={[styles.control, main && styles.controlMain]}>
      <Icon name={icon} color={main ? C.text : C.white} size={24} width={3} />
    </Pressable>
  );
}

function Small({ title, onPress }: { title: string; onPress: () => void }) {
  return (
    <Pressable onPress={onPress} style={styles.small} accessibilityRole="button">
      <Text style={styles.smallText}>{title}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: 12 },
  svg: { borderRadius: 14, overflow: 'hidden', alignSelf: 'center' },
  info: { flexDirection: 'row', alignItems: 'center', gap: 16 },
  phase: { ...DISPLAY, flex: 1, fontSize: 22, lineHeight: 30, color: C.white },
  angle: { alignItems: 'flex-end' },
  angleLabel: { color: C.onDarkSub, fontSize: 12 },
  angleNum: { ...DISPLAY, color: C.white, fontSize: 20, lineHeight: 26, minWidth: 48, textAlign: 'right' },
  controls: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  control: { width: 44, height: 48, alignItems: 'center', justifyContent: 'center' },
  controlMain: { width: 52, height: 52, borderRadius: 26, backgroundColor: C.ball },
  small: { minHeight: 44, minWidth: 68, alignItems: 'center', justifyContent: 'center', borderRadius: 22, paddingHorizontal: 12, backgroundColor: C.forestLight },
  smallText: { color: C.white, fontSize: 14, fontWeight: '700' },
  note: { color: C.onDarkSub, fontSize: 13 },
});
