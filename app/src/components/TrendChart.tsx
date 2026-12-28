/** 점수 추이 꺾은선 그래프 (선 하나). 점을 누르면 그 날짜·점수를 보여준다. */
import { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import Svg, { Circle, Line, Polygon, Polyline, Text as SvgText } from 'react-native-svg';

import type { StatPoint } from '../api/types';
import { formatDate } from '../utils/labels';
import { chartPoints } from '../utils/trend';
import { C, DISPLAY } from './ui';

const H = 160;
const PAD = 14;
const AXIS_W = 28; // 왼쪽 눈금 글자 자리

export default function TrendChart({ points, width }: { points: StatPoint[]; width: number }) {
  const [picked, setPicked] = useState<number | null>(null);
  const plotW = width - AXIS_W;
  const pts = chartPoints(points, plotW, H, PAD);
  if (pts.length === 0) return <Text style={styles.empty}>아직 점수가 없어요</Text>;
  const sel = pts.find((p) => p.analysisId === picked) ?? pts[pts.length - 1];
  const yOf = (score: number) => PAD + (H - PAD * 2) * (1 - score / 100);

  return (
    <View>
      <Text style={styles.readout}>
        <Text style={styles.readoutNum}>{sel.score}</Text>점  {formatDate(sel.date)}
      </Text>
      <Svg width={width} height={H}>
        {[0, 50, 100].map((v) => (
          <SvgText key={`t${v}`} x={AXIS_W - 6} y={yOf(v) + 4} fontSize={11} fill={C.sub} textAnchor="end">
            {v}
          </SvgText>
        ))}
        {[0, 50, 100].map((v) => (
          <Line key={`g${v}`} x1={AXIS_W} x2={width} y1={yOf(v)} y2={yOf(v)} stroke={C.line} strokeWidth={1} />
        ))}
        {pts.length > 1 ? (
          <Polygon opacity={0.13} fill={C.clay}
            points={[`${pts[0].x + AXIS_W},${yOf(0)}`, ...pts.map((p) => `${p.x + AXIS_W},${p.y}`), `${pts[pts.length - 1].x + AXIS_W},${yOf(0)}`].join(' ')} />
        ) : null}
        <Polyline
          points={pts.map((p) => `${p.x + AXIS_W},${p.y}`).join(' ')}
          fill="none" stroke={C.clay} strokeWidth={4} strokeLinejoin="round"
        />
        {pts.map((p) => (
          <Circle
            key={p.analysisId}
            cx={p.x + AXIS_W} cy={p.y} r={p === sel ? 9 : 5}
            fill={p === sel ? C.ball : C.card} stroke={C.clay} strokeWidth={3}
          />
        ))}
        {/* 누르기 쉽게 점보다 큰 투명 영역 */}
        {pts.map((p) => (
          <Circle key={`hit${p.analysisId}`} cx={p.x + AXIS_W} cy={p.y} r={18} fill="transparent"
            onPress={() => setPicked(p.analysisId)} />
        ))}
      </Svg>
    </View>
  );
}

const styles = StyleSheet.create({
  empty: { color: C.sub, fontSize: 14, paddingVertical: 12 },
  readout: { color: C.sub, fontSize: 14 },
  readoutNum: { ...DISPLAY, color: C.text, fontSize: 34 },
});
