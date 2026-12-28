/** 지표 하나의 점수 막대. */
import { StyleSheet, Text, View } from 'react-native';

import type { MetricOut } from '../api/types';
import { formatValue, metricLabel, scoreColor } from '../utils/labels';
import { C, DISPLAY } from './ui';

export default function ScoreCard({ metric }: { metric: MetricOut }) {
  const color = scoreColor(metric.score);
  const ref = metric.reference.length === 2
    ? `${formatValue(metric.code, metric.reference[0])} ~ ${formatValue(metric.code, metric.reference[1])}`
    : '-';
  return (
    <View style={styles.row}>
      <View style={styles.top}>
        <Text style={styles.name}>{metricLabel(metric.code)}</Text>
        <Text style={[styles.score, { color }]}>{metric.score ?? '-'}</Text>
      </View>
      <View style={styles.bar}>
        <View style={[styles.fill, { width: `${metric.score ?? 0}%`, backgroundColor: color }]} />
      </View>
      <Text style={styles.sub}>내 값 {formatValue(metric.code, metric.value)} · 목표 {ref}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  row: { gap: 5, paddingVertical: 5 },
  top: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'flex-end' },
  name: { fontSize: 16, fontWeight: '600', color: C.text, paddingBottom: 2 },
  score: { ...DISPLAY, fontSize: 26, lineHeight: 32 },
  bar: { height: 12, backgroundColor: C.bg, borderRadius: 6, overflow: 'hidden' },
  fill: { height: 12, borderRadius: 6 },
  sub: { color: C.sub, fontSize: 13 },
});
