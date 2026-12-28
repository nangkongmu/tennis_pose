/**
 * 분석 기록 (F5): 지표별 점수 추이 그래프 + 지난 분석 목록.
 * '비교하기'를 누르고 두 개를 고르면 나란히 비교 화면으로 간다.
 */
import { useEffect, useState } from 'react';
import { Pressable, StyleSheet, Text, useWindowDimensions, View } from 'react-native';

import type { AnalysisListItem, StatsOut } from '../api/types';
import { BouncingBall } from '../components/art';
import Icon from '../components/Icon';
import TrendChart from '../components/TrendChart';
import { Button, C, Card, Chips, DISPLAY, ErrorText, Heading, Page } from '../components/ui';
import { useAppStore } from '../store/useAppStore';
import { METRIC_LABELS, STATUS_LABELS, formatDate, scoreColor } from '../utils/labels';
import { scoreChange } from '../utils/trend';

const TABS: [string, string][] = [['total', '총점'], ...Object.entries(METRIC_LABELS)];

export default function HistoryScreen() {
  const { api, go } = useAppStore();
  const { width } = useWindowDimensions();
  const [items, setItems] = useState<AnalysisListItem[] | null>(null);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loadingMore, setLoadingMore] = useState(false);
  const [stats, setStats] = useState<StatsOut | null>(null);
  const [tab, setTab] = useState('total');
  const [comparing, setComparing] = useState(false);
  const [picked, setPicked] = useState<number[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const a = api();
    a.listAnalyses().then((p) => { setItems(p.items); setTotal(p.total); }).catch((e: Error) => setError(e.message));
    a.stats().then(setStats).catch((e: Error) => setError(e.message));
  }, [api]);

  async function loadMore() {
    setLoadingMore(true);
    try {
      const p = await api().listAnalyses(page + 1);
      // 그 사이 새 분석이 생겨 한 칸씩 밀렸으면 겹치는 것은 뺀다
      setItems((old) => [...(old ?? []), ...p.items.filter((n) => !old?.some((o) => o.id === n.id))]);
      setPage(page + 1);
      setTotal(p.total);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoadingMore(false);
    }
  }

  const series = stats ? (tab === 'total' ? stats.total_score : stats.metrics[tab] ?? []) : [];
  const change = scoreChange(series);

  function onItem(it: AnalysisListItem) {
    if (!comparing) {
      go({ name: 'result', analysisId: it.id });
      return;
    }
    if (it.status !== 'done') return;
    setPicked((p) => (p.includes(it.id) ? p.filter((x) => x !== it.id) : [...p, it.id].slice(-2)));
  }

  function openCompare() {
    const [x, y] = [...picked].sort((a, b) => a - b); // 먼저 분석한 쪽이 '이전'
    go({ name: 'compare', beforeId: x, afterId: y });
  }

  return (
    <Page title="분석 기록">
      <ErrorText message={error} />
      <Card title="점수 변화">
        <Chips scroll options={TABS} value={tab} onChange={setTab} />
        {!stats && !error ? <BouncingBall /> : null}
        {stats ? <TrendChart key={tab} points={series} width={width - 32 - 36} /> : null}
        {change !== null ? (
          <Text style={styles.sub}>
            처음보다 {change > 0 ? `${change}점 올랐어요` : change < 0 ? `${-change}점 내려갔어요` : '그대로예요'}
          </Text>
        ) : null}
      </Card>

      <View style={styles.listHead}>
        <Heading>지난 분석</Heading>
        <Pressable onPress={() => { setComparing(!comparing); setPicked([]); }} style={styles.linkBtn} accessibilityRole="button">
          <Text style={styles.link}>{comparing ? '취소' : '두 스윙 비교하기'}</Text>
        </Pressable>
      </View>
      {comparing ? (
        <Text style={styles.sub}>비교할 분석 2개를 골라 주세요 ({picked.length}/2)</Text>
      ) : null}
      {comparing && picked.length === 2 ? <Button title="나란히 비교" onPress={openCompare} /> : null}

      {!items && !error ? <BouncingBall /> : null}
      {items && items.length === 0 ? <Text style={styles.sub}>아직 분석한 영상이 없어요</Text> : null}
      {items?.map((it) => {
        const on = picked.includes(it.id);
        return (
          <Pressable key={it.id} onPress={() => onItem(it)}>
            <View style={[styles.item, on && styles.itemOn, comparing && it.status !== 'done' && { opacity: 0.4 }]}>
              {comparing ? <Icon name={on ? 'boxOn' : 'box'} color={on ? C.clay : C.sub} size={26} /> : null}
              <View style={{ flex: 1 }}>
                <Text style={styles.title}>포핸드 #{it.id}</Text>
                <Text style={styles.sub}>{formatDate(it.created_at)} · {STATUS_LABELS[it.status]}</Text>
              </View>
              <Text style={[styles.score, { color: scoreColor(it.total_score) }]}>
                {it.total_score ?? '-'}
              </Text>
            </View>
          </Pressable>
        );
      })}
      {items && items.length < total ? (
        <Button title="더 보기" kind="ghost" onPress={() => void loadMore()} loading={loadingMore} />
      ) : null}
    </Page>
  );
}

const styles = StyleSheet.create({
  listHead: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginTop: 6 },
  linkBtn: { minHeight: 44, justifyContent: 'center' },
  link: { color: C.clay, fontSize: 15, fontWeight: '700' },
  item: {
    flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 76,
    backgroundColor: C.card, borderRadius: 16, paddingHorizontal: 18, paddingVertical: 12, borderWidth: 2, borderColor: C.card,
  },
  itemOn: { borderColor: C.clay },
  title: { fontSize: 17, fontWeight: '700', color: C.text },
  sub: { color: C.sub, fontSize: 14 },
  score: { ...DISPLAY, fontSize: 36, lineHeight: 44 },
});
