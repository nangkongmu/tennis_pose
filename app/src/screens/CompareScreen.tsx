/** 이전 스윙과 나란히 비교 (F5): 스켈레톤 영상 두 개 + 총점·지표별 점수 변화. */
import { useVideoPlayer, VideoView } from 'expo-video';
import { useEffect, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import type { AnalysisOut } from '../api/types';
import { BouncingBall } from '../components/art';
import { C, Card, DISPLAY, ErrorText, Page } from '../components/ui';
import { useAppStore } from '../store/useAppStore';
import { formatDate, formatValue, scoreColor } from '../utils/labels';
import { compareRows } from '../utils/trend';

export default function CompareScreen({ beforeId, afterId }: { beforeId: number; afterId: number }) {
  const { api } = useAppStore();
  const [pair, setPair] = useState<[AnalysisOut, AnalysisOut] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const a = api();
    Promise.all([a.getAnalysis(beforeId), a.getAnalysis(afterId)])
      .then(([x, y]) => setPair([x, y]))
      .catch((e: Error) => setError(e.message));
  }, [api, beforeId, afterId]);

  return (
    <Page title="스윙 비교" tone="forest" hero={pair ? (
      <View style={styles.videos}>
        <SideVideo label="이전" a={pair[0]} />
        <SideVideo label="이번" a={pair[1]} />
      </View>
    ) : null}>
      <ErrorText message={error} />
      {!pair && !error ? <BouncingBall /> : null}
      {pair ? (
          <Card title="점수 비교">
            <View style={styles.row}>
              <Text style={[styles.cell, styles.name, styles.head]}>지표</Text>
              <Text style={[styles.cell, styles.head]}>이전</Text>
              <Text style={[styles.cell, styles.head]}>이번</Text>
              <Text style={[styles.cell, styles.head]}>변화</Text>
            </View>
            {compareRows(pair[0], pair[1]).map((r) => (
              <View key={r.code} style={styles.row}>
                <Text style={[styles.cell, styles.name]}>{r.label}</Text>
                <ScoreCell score={r.before} value={r.code === 'total' ? null : formatValue(r.code, r.beforeValue)} />
                <ScoreCell score={r.after} value={r.code === 'total' ? null : formatValue(r.code, r.afterValue)} />
                <Text style={[styles.cell, styles.diff, { color: r.diff === null || r.diff === 0 ? C.sub : r.diff > 0 ? '#1E8E3E' : '#D93025' }]}>
                  {r.diff === null ? '-' : r.diff > 0 ? `▲${r.diff}` : r.diff < 0 ? `▼${-r.diff}` : '0'}
                </Text>
              </View>
            ))}
            <Text style={styles.note}>점수 아래 작은 글씨는 실제 값(각도·비율)이에요.</Text>
          </Card>
      ) : null}
    </Page>
  );
}

function ScoreCell({ score, value }: { score: number | null; value: string | null }) {
  return (
    <View style={styles.cell}>
      <Text style={[styles.score, { color: scoreColor(score) }]}>{score ?? '-'}</Text>
      {value ? <Text style={styles.value}>{value}</Text> : null}
    </View>
  );
}

function SideVideo({ label, a }: { label: string; a: AnalysisOut }) {
  const player = useVideoPlayer(a.result_video_url, (p) => {
    p.loop = true;
    p.muted = true;
    p.play();
  });
  return (
    <View style={styles.videoBox}>
      <Text style={styles.videoLabel}>{label}</Text>
      <Text style={styles.videoDate}>{formatDate(a.created_at)}</Text>
      {a.result_video_url ? (
        <VideoView player={player} style={styles.video} contentFit="contain" nativeControls />
      ) : (
        <Text style={styles.videoDate}>영상 없음</Text>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  videos: { flexDirection: 'row', gap: 10, paddingHorizontal: 16, paddingBottom: 12 },
  videoBox: { flex: 1 },
  videoLabel: { ...DISPLAY, fontSize: 20, lineHeight: 26, color: C.white },
  videoDate: { fontSize: 13, color: C.onDarkSub, marginBottom: 8 },
  video: { width: '100%', aspectRatio: 9 / 16, backgroundColor: '#000', borderRadius: 12 },
  row: { flexDirection: 'row', alignItems: 'center', paddingVertical: 8, borderBottomWidth: 1, borderBottomColor: C.line },
  cell: { flex: 1, alignItems: 'center', textAlign: 'center' },
  name: { flex: 1.4, textAlign: 'left', color: C.text, fontSize: 15, fontWeight: '600' },
  head: { color: C.sub, fontSize: 13, fontWeight: '600' },
  score: { ...DISPLAY, fontSize: 22, lineHeight: 28, textAlign: 'center' },
  value: { fontSize: 13, color: C.sub, textAlign: 'center' },
  diff: { fontSize: 15, fontWeight: '700' },
  note: { color: C.sub, fontSize: 13 },
});
