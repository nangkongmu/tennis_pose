/** 지표 하나의 점수 막대. */
import { StyleSheet, Text, View } from 'react-native';

import type { MetricOut } from '../api/types';
import { formatValue, metricLabel, scoreColor } from '../utils/labels';
import { C } from './ui';

export default function ScoreCard({ metric }: { metric: MetricOut }) {
  const color = scoreColor(metric.score);
  const ref = metric.reference.length === 2
    ? `${formatValue(metric.code, metric.reference[0])} ~ ${formatValue(metric.code, metric.reference[1])}`
    : '-';
  return (
    <View style={styles.row}>
      <View style={styles.top}>
        <Text style={styles.name}>{metricLabel(metric.code)}</Text>
        <Text style={[styles.score, { color }]}>{metric.score === null ? '-' : `${metric.score}점`}</Text>
      </View>
      <View style={styles.bar}>
        <View style={[styles.fill, { width: `${metric.score ?? 0}%`, backgroundColor: color }]} />
      </View>
      <Text style={styles.sub}>내 값 {formatValue(metric.code, metric.value)} · 목표 {ref}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  row: { gap: 4, paddingVertical: 4 },
  top: { flexDirection: 'row', justifyContent: 'space-between' },
  name: { fontSize: 15, fontWeight: '600', color: C.text },
  score: { fontSize: 15, fontWeight: '700' },
  bar: { height: 8, backgroundColor: C.line, borderRadius: 4, overflow: 'hidden' },
  fill: { height: 8 },
  sub: { color: C.sub, fontSize: 12 },
});
