/** 분석 기록 (F5의 첫 단계): 지난 분석 목록. 누르면 결과 화면. */
import { useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';

import type { AnalysisListItem } from '../api/types';
import { C, Card, ErrorText, Page } from '../components/ui';
import { useAppStore } from '../store/useAppStore';
import { STATUS_LABELS, formatDate, scoreColor } from '../utils/labels';

export default function HistoryScreen() {
  const { api, go } = useAppStore();
  const [items, setItems] = useState<AnalysisListItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api().listAnalyses().then((p) => setItems(p.items)).catch((e: Error) => setError(e.message));
  }, [api]);

  return (
    <Page title="분석 기록">
      <ErrorText message={error} />
      {!items && !error ? <ActivityIndicator color={C.primary} /> : null}
      {items && items.length === 0 ? <Text style={styles.sub}>아직 분석한 영상이 없어요</Text> : null}
      {items?.map((it) => (
        <Pressable key={it.id} onPress={() => go({ name: 'result', analysisId: it.id })}>
          <Card>
            <View style={styles.row}>
              <View>
                <Text style={styles.title}>포핸드 #{it.id}</Text>
                <Text style={styles.sub}>{formatDate(it.created_at)} · {STATUS_LABELS[it.status]}</Text>
              </View>
              <Text style={[styles.score, { color: scoreColor(it.total_score) }]}>
                {it.total_score !== null ? `${it.total_score}점` : '-'}
              </Text>
            </View>
          </Card>
        </Pressable>
      ))}
    </Page>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  title: { fontSize: 16, fontWeight: '600', color: C.text },
  sub: { color: C.sub, fontSize: 13 },
  score: { fontSize: 22, fontWeight: '800' },
});
