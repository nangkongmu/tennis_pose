/** 카메라 화면 위에 관절(서버가 찾은 0~1 좌표)을 선으로 그린다. */
import { StyleSheet } from 'react-native';
import Svg, { Circle, Line } from 'react-native-svg';

import { DRAWN_JOINTS, SKELETON_EDGES } from '../avatar/skeleton';
import { C } from '../theme';

const MIN_VIS = 0.5;

export default function SkeletonOverlay({ landmarks, width, height }: {
  landmarks: [number, number, number][];
  width: number;
  height: number;
}) {
  const p = (i: number) => landmarks[i];
  return (
    <Svg width={width} height={height} style={StyleSheet.absoluteFill} pointerEvents="none">
      {SKELETON_EDGES.map(([a, b]) =>
        p(a) && p(b) && p(a)[2] >= MIN_VIS && p(b)[2] >= MIN_VIS ? (
          <Line
            key={`${a}-${b}`}
            x1={p(a)[0] * width} y1={p(a)[1] * height}
            x2={p(b)[0] * width} y2={p(b)[1] * height}
            stroke={C.ball} strokeWidth={4} strokeLinecap="round"
          />
        ) : null,
      )}
      {DRAWN_JOINTS.map((i) =>
        p(i) && p(i)[2] >= MIN_VIS ? (
          <Circle key={i} cx={p(i)[0] * width} cy={p(i)[1] * height} r={4} fill="#fff" />
        ) : null,
      )}
    </Svg>
  );
}
