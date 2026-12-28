/** 앱에서 쓰는 그림: 테니스공, 코트, 포핸드 치는 선수. */
import { memo, useEffect, useRef, useState } from 'react';
import { Animated, Easing, Pressable, StyleSheet, View } from 'react-native';
import Svg, { Circle, Ellipse, G, Line, Path, Polygon, Rect } from 'react-native-svg';

import { HERO_IMPACT, HERO_JOINTS, HERO_SWING } from '../avatar/heroSwing';
import { J, type XY } from '../avatar/skeleton';
import { C } from '../theme';
import { useReduceMotion } from './motion';

/** 테니스공 (Svg 안에서 쓴다). */
export function BallShape({ x, y, r, turn = -20 }: { x: number; y: number; r: number; turn?: number }) {
  return (
    <G transform={`translate(${x} ${y}) scale(${r})`}>
      <Circle r={1} fill={C.ball} />
      <Path d="M.94 -.34A1 1 0 0 1 -.64 .77A1.22 1.22 0 0 0 .94 -.34Z" fill={C.ballShade} />
      <G transform={`rotate(${turn})`}>
        <Path d="M-.8 -.6Q-.1 0 -.8 .6M.8 -.6Q.1 0 .8 .6" stroke={C.white} strokeWidth={0.1} fill="none" />
      </G>
    </G>
  );
}

type Pt = (joint: number) => XY;

const mid = (a: XY, b: XY): XY => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
const HEAD_LEN = 0.62; // 손목에서 라켓 머리 가운데까지

/** 라켓 방향: 팔뚝 방향. 팔뚝이 카메라 쪽을 향해 짧게 보일 때는 어깨→손목 방향을 섞어 흔들리지 않게 한다. */
function racketDir(p: Pt): XY {
  const [s, e, w] = [p(J.R_SHOULDER), p(J.R_ELBOW), p(J.R_WRIST)];
  const dx = (w[0] - e[0]) + 0.35 * (w[0] - s[0]);
  const dy = (w[1] - e[1]) + 0.35 * (w[1] - s[1]);
  const len = Math.hypot(dx, dy) || 1;
  return [dx / len, dy / len];
}

function poseAt(frame: number): Pt {
  const f = HERO_SWING[frame];
  return (joint) => f[HERO_JOINTS.indexOf(joint)];
}

const TIPS: { hand: XY; tip: XY }[] = HERO_SWING.map((_, i) => {
  const p = poseAt(i);
  const d = racketDir(p);
  const w = p(J.R_WRIST);
  return { hand: [w[0] + d[0] * 0.35, w[1] + d[1] * 0.35], tip: [w[0] + d[0] * 0.95, w[1] + d[1] * 0.95] };
});

const str = (pts: XY[]) => pts.map((q) => `${q[0].toFixed(3)},${q[1].toFixed(3)}`).join(' ');

/** 선수 한 명 (좌표 단위는 몸통 길이). */
function Player({ frame }: { frame: number }) {
  const p = poseAt(frame);
  const skin = '#FFD2B0';
  const shirt = C.ball;
  const shorts = C.white;
  const shoe = C.white;
  const limb = (a: XY, b: XY, w: number, color: string, key: string) => (
    <Line key={key} x1={a[0]} y1={a[1]} x2={b[0]} y2={b[1]} stroke={color} strokeWidth={w} strokeLinecap="round" />
  );
  const leg = (hip: number, knee: number, ankle: number, foot: number, k: string) => {
    const [h, n, a, f] = [p(hip), p(knee), p(ankle), p(foot)];
    const hem: XY = [h[0] + (n[0] - h[0]) * 0.62, h[1] + (n[1] - h[1]) * 0.62];
    return [
      limb(n, a, 0.19, skin, `${k}s`),
      limb(h, n, 0.25, skin, `${k}t`),
      limb(h, hem, 0.36, shorts, `${k}p`),
      limb([a[0], a[1] + 0.06], [f[0], f[1]], 0.18, shoe, `${k}f`),
    ];
  };
  const arm = (s: number, e: number, w: number, k: string) => {
    const [a, b, c] = [p(s), p(e), p(w)];
    return [
      limb(b, c, 0.14, skin, `${k}f`),
      limb(a, b, 0.17, skin, `${k}u`),
      limb(a, mid(a, b), 0.25, shirt, `${k}s`),
    ];
  };
  const [ls, rs, lh, rh, nose] = [p(J.L_SHOULDER), p(J.R_SHOULDER), p(J.L_HIP), p(J.R_HIP), p(J.NOSE)];
  const neck = mid(ls, rs);
  const head: XY = [nose[0] - 0.06, nose[1] - 0.06];
  const d = racketDir(p);
  const w = p(J.R_WRIST);
  const deg = (Math.atan2(d[1], d[0]) * 180) / Math.PI;
  const frameColor = C.white;
  return (
    <G>
      {arm(J.L_SHOULDER, J.L_ELBOW, J.L_WRIST, 'la')}
      {leg(J.L_HIP, J.L_KNEE, J.L_ANKLE, J.L_FOOT, 'll')}
      {leg(J.R_HIP, J.R_KNEE, J.R_ANKLE, J.R_FOOT, 'rl')}
      {limb(neck, head, 0.17, skin, 'neck')}
      <Polygon points={str([ls, rs, rh, lh])} fill={shirt} stroke={shirt} strokeWidth={0.27} strokeLinejoin="round" />
      <Circle cx={head[0]} cy={head[1]} r={0.215} fill="#3A1D12" />
      <Circle cx={head[0] + 0.05} cy={head[1] + 0.05} r={0.175} fill={skin} />
            <Line x1={head[0] - 0.19} y1={head[1] - 0.07} x2={head[0] + 0.2} y2={head[1] - 0.07}
        stroke={C.white} strokeWidth={0.075} strokeLinecap="round" />
      <G transform={`translate(${w[0]} ${w[1]}) rotate(${deg})`}>
        <Line x1={-0.05} y1={0} x2={HEAD_LEN - 0.27} y2={0} stroke={frameColor} strokeWidth={0.06} strokeLinecap="round" />
        <Ellipse cx={HEAD_LEN} cy={0} rx={0.3} ry={0.21} stroke={frameColor} strokeWidth={0.055}
          fill="rgba(255,255,255,0.28)" />
      </G>
      {arm(J.R_SHOULDER, J.R_ELBOW, J.R_WRIST, 'ra')}
    </G>
  );
}

const LAST = HERO_SWING.length - 1;
const GROUND = 1.86; // 발바닥 높이 (몸통 단위)

/** 라켓이 지나간 자리. */
function Swoosh({ to }: { to: number }) {
  const from = Math.max(0, to - 11);
  const seg = TIPS.slice(from, to + 1);
  if (seg.length < 2) return null;
  return <Polygon points={str([...seg.map((t) => t.tip), ...seg.map((t) => t.hand).reverse()])} fill={C.ball} opacity={0.5} />;
}

/** 멈춘 선수 그림 (카드용). */
export const SwingStill = memo(function SwingStill({ width, height, frame, mirror = false, scale, trail = true }: {
  width: number;
  height: number;
  frame: number;
  trail?: boolean;
  mirror?: boolean;
  scale: number;
}) {
  return (
    <Svg width={width} height={height}>
      <G transform={`translate(${width / 2} ${height - GROUND * scale}) scale(${mirror ? -scale : scale} ${scale})`}>
        {trail ? <Swoosh to={frame} /> : null}
        <Player frame={frame} />
      </G>
    </Svg>
  );
});

/** 코트: 뒤쪽 초록 막, 붉은 흙, 흰 선. 크기가 같으면 다시 그리지 않는다. */
const Court = memo(function Court({ width: w, height: h, floor }: { width: number; height: number; floor: number }) {
  const folds = Array.from({ length: Math.ceil(w / 64) }, (_, i) => i * 64 + 30);
  return (
    <Svg width={w} height={h} style={StyleSheet.absoluteFill}>
      <Rect width={w} height={floor} fill={C.forest} />
      {folds.map((x) => <Rect key={x} x={x} width={22} height={floor} fill={C.forestDark} opacity={0.45} />)}
      <Rect y={floor - 9} width={w} height={9} fill={C.forestDark} />
      <Rect y={floor} width={w} height={h - floor} fill={C.clay} />
      <Rect y={floor} width={w} height={14} fill={C.clayDark} />
      <Path d={`M0 ${floor + 42}H${w}`} stroke={C.white} strokeWidth={5} />
      <Path d={`M${w * 0.16} ${floor + 42}L${-w * 0.3} ${h + 40}M${w * 0.84} ${floor + 42}L${w * 1.3} ${h + 40}`}
        stroke={C.white} strokeWidth={7} />
    </Svg>
  );
});

/** 홈 화면 그림: 코트 위에서 포핸드를 한 번 친다. 누르면 다시 친다. */
export function SwingHero({ width, height, floor, mirror = false }: {
  width: number;
  height: number;
  floor: number; // 초록 막과 흙이 만나는 높이
  mirror?: boolean;
}) {
  const reduce = useReduceMotion();
  const [frame, setFrame] = useState(LAST);
  const [run, setRun] = useState(0);

  useEffect(() => {
    if (reduce !== false) return;
    let f = 0;
    setFrame(0);
    const id = setInterval(() => {
      f += 1;
      setFrame(Math.min(f, LAST));
      if (f >= LAST) clearInterval(id);
    }, 45);
    return () => clearInterval(id);
  }, [reduce, run]);

  const s = Math.min(width / 5.1, 84);
  const feet = floor + 74;
  const hit = TIPS[HERO_IMPACT].tip;
  // 공: 맞기 전엔 날아오고, 맞은 뒤엔 앞으로 날아간다
  const t = frame - HERO_IMPACT;
  const ball: XY = t < 0 ? [hit[0] - t * 0.14, hit[1] - 0.02 * t * t * 0.2] : [hit[0] + t * 0.13, hit[1] - t * 0.12];
  return (
    <Pressable onPress={() => setRun(run + 1)} accessibilityRole="button" accessibilityLabel="스윙 그림 다시 보기"
      style={{ width, height }}>
      <Court width={width} height={height} floor={floor} />
      <Svg width={width} height={height} style={StyleSheet.absoluteFill}>
        <G transform={`translate(${width * (mirror ? 0.54 : 0.46)} ${feet - GROUND * s}) scale(${mirror ? -s : s} ${s})`}>
          <Ellipse cx={0.05} cy={GROUND - 0.02} rx={1.05} ry={0.13} fill={C.clayDark} />
          <Swoosh to={frame} />
          <Player frame={frame} />
          <BallShape x={ball[0]} y={ball[1]} r={0.13} />
        </G>
      </Svg>
    </Pressable>
  );
}

/** 로그인 화면 그림: 흰 선에 걸친 커다란 공. */
export const BallHero = memo(function BallHero({ width: w, height: h }: { width: number; height: number }) {
  const r = Math.min(w * 0.37, h * 0.42);
  const [x, y] = [w * 0.84, h * 0.47];
  return (
    <Svg width={w} height={h} style={StyleSheet.absoluteFill}>
      <Rect width={w} height={h} fill={C.clay} />
      <Path d={`M${-w * 0.1} ${h * 0.86}L${w * 1.1} ${h * 0.62}`} stroke={C.white} strokeWidth={26} />
      <Ellipse cx={x - r * 0.35} cy={y + r * 0.93} rx={r * 1.05} ry={r * 0.24} fill={C.clayDark} opacity={0.75} />
      <BallShape x={x} y={y} r={r} turn={-28} />
    </Svg>
  );
});

/** 기다리는 동안 코트에서 튀는 공. */
export function BouncingBall({ size = 34, shadow = C.line }: { size?: number; shadow?: string }) {
  const reduce = useReduceMotion();
  const v = useRef(new Animated.Value(0)).current;
  useEffect(() => {
    if (reduce !== false) return;
    const up = Animated.timing(v, { toValue: 1, duration: 380, easing: Easing.out(Easing.quad), useNativeDriver: true });
    const down = Animated.timing(v, { toValue: 0, duration: 380, easing: Easing.in(Easing.quad), useNativeDriver: true });
    const loop = Animated.loop(Animated.sequence([up, down]));
    loop.start();
    return () => loop.stop();
  }, [reduce, v]);
  const lift = size * 1.5;
  return (
    <View style={{ height: size + lift + 6, alignItems: 'center', justifyContent: 'flex-end', alignSelf: 'center' }}
      accessibilityRole="progressbar" accessibilityLabel="기다리는 중">
      <Animated.View style={{
        position: 'absolute', bottom: 0, width: size, height: 8, borderRadius: 4, backgroundColor: shadow,
        transform: [{ scaleX: v.interpolate({ inputRange: [0, 1], outputRange: [1, 0.5] }) }],
      }} />
      <Animated.View style={{
        marginBottom: 4,
        transform: [{ translateY: v.interpolate({ inputRange: [0, 1], outputRange: [0, -lift] }) }],
      }}>
        <Svg width={size} height={size}><BallShape x={size / 2} y={size / 2} r={size / 2} /></Svg>
      </Animated.View>
    </View>
  );
}
