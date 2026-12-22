/** 결과 (F3, F4): 분석이 끝날 때까지 기다린 뒤 총점, 스켈레톤 영상, 지표 점수, 피드백, 모범 동작을 보여준다. */
import { useVideoPlayer, VideoView } from 'expo-video';
import { useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';

import type { AnalysisOut } from '../api/types';
import { useReferenceMotion } from '../avatar/useReferenceMotion';
import DemoPlayer from '../components/DemoPlayer';
import JointDetail from '../components/JointDetail';
import ScoreCard from '../components/ScoreCard';
import { Button, C, Card, ErrorText, Page } from '../components/ui';
import { useAppStore } from '../store/useAppStore';
import { jointsOf } from '../utils/joints';
import { STATUS_LABELS, levelLabel, metricLabel, scoreColor, setupWarnings } from '../utils/labels';

const POLL_MS = 3000;

export default function ResultScreen({ analysisId }: { analysisId: number }) {
  const { api, user, replace } = useAppStore();
  const [a, setA] = useState<AnalysisOut | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState(0); // 고른 피드백 순서
  const [joint, setJoint] = useState<string | null>(null); // 세부 분석에서 고른 관절 (있으면 피드백보다 먼저)
  const [retry, setRetry] = useState(0);
  const [retrying, setRetrying] = useState(false);
  const [waited, setWaited] = useState(0);

  // 분석이 끝날 때까지 3초마다 확인
  useEffect(() => {
    let alive = true;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const started = Date.now();
    const tick = async () => {
      try {
        const res = await api().getAnalysis(analysisId);
        if (!alive) return;
        setA(res);
        setError(null);
        if (res.status === 'queued' || res.status === 'processing') {
          setWaited(Math.round((Date.now() - started) / 1000));
          timer = setTimeout(tick, POLL_MS);
        }
      } catch (e) {
        if (!alive) return;
        setError(e instanceof Error ? e.message : String(e));
        timer = setTimeout(tick, POLL_MS * 2);
      }
    };
    tick();
    return () => {
      alive = false;
      if (timer) clearTimeout(timer);
    };
  }, [api, analysisId, retry]);

  async function reanalyze(videoId: number) {
    setRetrying(true);
    try {
      setA(await api().requestAnalysis(videoId));
      setWaited(0);
      setRetry((n) => n + 1);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setRetrying(false);
    }
  }

  if (!a || a.status === 'queued' || a.status === 'processing') {
    return (
      <Page title="분석 결과">
        <Card>
          <ActivityIndicator size="large" color={C.primary} />
          <Text style={styles.center}>{a ? STATUS_LABELS[a.status] : '불러오는 중'}… {waited > 0 ? `${waited}초` : ''}</Text>
          <Text style={styles.centerSub}>보통 30초~1분 걸려요. 이 화면을 나가도 분석은 계속돼요.</Text>
          <ErrorText message={error} />
        </Card>
      </Page>
    );
  }

  if (a.status === 'failed') {
    return (
      <Page title="분석 결과">
        <Card>
          <Text style={styles.h}>분석하지 못했어요 😢</Text>
          <Text style={styles.sub}>{a.error_message ?? '알 수 없는 오류'}</Text>
          <ErrorText message={error} />
          <Button title="다시 분석하기" onPress={() => void reanalyze(a.video_id)} loading={retrying} />
          <Button title="다른 영상 올리기" kind="ghost" onPress={() => replace({ name: 'upload' })} />
        </Card>
      </Page>
    );
  }

  const warnings = setupWarnings(a.details);
  const highlight = joint ?? a.feedbacks[selected]?.highlight_joint ?? null;
  const joints = jointsOf(a.details);

  return (
    <Page title="분석 결과">
      {warnings.length > 0 ? (
        <View style={styles.warn}>
          <Text style={styles.warnTitle}>⚠️ 촬영 조건이 맞지 않아 점수가 정확하지 않을 수 있어요</Text>
          {warnings.map((w) => <Text key={w} style={styles.warnText}>· {w}</Text>)}
          <Text style={styles.warnText}>다음엔 '촬영 가이드로 찍기'를 써 보세요.</Text>
        </View>
      ) : null}

      <Card>
        <View style={styles.totalRow}>
          <Text style={[styles.total, { color: scoreColor(a.total_score) }]}>{a.total_score ?? '-'}</Text>
          <Text style={styles.totalUnit}>/ 100점</Text>
        </View>
        <Text style={styles.centerSub}>
          {levelLabel(a.target_level)} 기준으로 채점했어요
          {a.estimated_level ? ` · 추정 실력 ${levelLabel(a.estimated_level)}` : ''}
        </Text>
        {a.provisional ? <Text style={styles.note}>※ 아직 임시 기준이라 점수는 참고만 해 주세요</Text> : null}
      </Card>

      {a.result_video_url ? <SkeletonVideo url={a.result_video_url} /> : null}

      <Card>
        <Text style={styles.h}>고칠 점</Text>
        {a.feedbacks.length === 0 ? <Text style={styles.sub}>잘하고 있어요! 지금처럼 치면 돼요 👍</Text> : null}
        {a.feedbacks.map((f, i) => (
          <Pressable key={f.priority} onPress={() => { setSelected(i); setJoint(null); }}
            style={[styles.fb, joint === null && i === selected && f.highlight_joint !== null && styles.fbOn]}>
            <Text style={styles.fbTitle}>{f.priority}. {metricLabel(f.metric)}</Text>
            <Text style={styles.fbText}>{f.message}</Text>
          </Pressable>
        ))}
        {highlight ? <Text style={styles.note}>항목을 누르면 아래 모범 동작에서 그 관절이 빨갛게 보여요</Text> : null}
      </Card>

      <Card>
        <Text style={styles.h}>모범 동작</Text>
        <ReferenceDemo highlight={highlight} hand={user?.dominant_hand ?? 'right'} />
      </Card>

      <Card>
        <Text style={styles.h}>지표 점수</Text>
        {a.metrics.map((m) => <ScoreCard key={m.code} metric={m} />)}
      </Card>

      {joints.length > 0 ? (
        <JointDetail joints={joints} provisional={a.provisional === true} selected={joint} onSelect={setJoint} />
      ) : null}
    </Page>
  );
}

function ReferenceDemo({ highlight, hand }: { highlight: string | null; hand: 'right' | 'left' }) {
  const { ref, error } = useReferenceMotion();
  if (error) return <ErrorText message={error} />;
  if (!ref?.motion) return <ActivityIndicator color={C.primary} />;
  return <DemoPlayer motion={ref.motion} highlight={highlight} hand={hand} />;
}

function SkeletonVideo({ url }: { url: string }) {
  const player = useVideoPlayer(url, (p) => {
    p.loop = true;
    p.muted = true;
    p.play();
  });
  return (
    <Card>
      <Text style={styles.h}>내 스윙</Text>
      <VideoView player={player} style={styles.video} contentFit="contain" nativeControls />
    </Card>
  );
}

const styles = StyleSheet.create({
  center: { textAlign: 'center', fontSize: 16, color: C.text, marginTop: 8 },
  centerSub: { textAlign: 'center', fontSize: 13, color: C.sub },
  h: { fontSize: 17, fontWeight: '700', color: C.text },
  sub: { color: C.sub, fontSize: 14 },
  note: { color: C.sub, fontSize: 12, textAlign: 'center' },
  totalRow: { flexDirection: 'row', alignItems: 'baseline', justifyContent: 'center', gap: 6 },
  total: { fontSize: 56, fontWeight: '800' },
  totalUnit: { fontSize: 18, color: C.sub },
  video: { width: '100%', aspectRatio: 9 / 16, maxHeight: 480, backgroundColor: '#000', borderRadius: 8 },
  fb: { borderRadius: 8, padding: 10, borderWidth: 1, borderColor: C.line, gap: 4 },
  fbOn: { borderColor: C.danger, backgroundColor: '#FCE8E6' },
  fbTitle: { fontWeight: '700', color: C.text },
  fbText: { color: C.text, fontSize: 15, lineHeight: 21 },
  warn: { backgroundColor: '#FEF7E0', borderColor: '#F9AB00', borderWidth: 1, borderRadius: 12, padding: 12, gap: 4 },
  warnTitle: { fontWeight: '700', color: '#7A4F01', fontSize: 15 },
  warnText: { color: '#7A4F01', fontSize: 14 },
});
