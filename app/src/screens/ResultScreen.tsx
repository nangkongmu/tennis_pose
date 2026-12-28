/** 결과 (F3, F4): 분석이 끝날 때까지 기다린 뒤 총점, 스켈레톤 영상, 지표 점수, 피드백, 모범 동작을 보여준다. */
import { useVideoPlayer, VideoView } from 'expo-video';
import { useEffect, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import Svg, { Circle } from 'react-native-svg';

import type { AnalysisOut } from '../api/types';
import { useReferenceMotion } from '../avatar/useReferenceMotion';
import { BouncingBall } from '../components/art';
import DemoPlayer from '../components/DemoPlayer';
import JointDetail from '../components/JointDetail';
import ScoreCard from '../components/ScoreCard';
import Icon from '../components/Icon';
import { useCountUp } from '../components/motion';
import { Button, C, Card, DISPLAY, ErrorText, Page } from '../components/ui';
import { useAppStore } from '../store/useAppStore';
import { jointsOf } from '../utils/joints';
import { STATUS_LABELS, levelLabel, metricLabel, scoreColorOnDark, setupWarnings } from '../utils/labels';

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
          <BouncingBall size={48} />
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
        <Card title="분석하지 못했어요">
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
    <Page title="분석 결과" tone="forest" hero={(
      <View style={styles.hero}>
        <TotalScore score={a.total_score} />
        <Text style={styles.heroSub}>
          {levelLabel(a.target_level)} 기준으로 채점했어요
          {a.estimated_level ? ` · 추정 실력 ${levelLabel(a.estimated_level)}` : ''}
        </Text>
        {a.provisional ? <Text style={styles.heroSub}>아직 임시 기준이라 점수는 참고만 해 주세요</Text> : null}
      </View>
    )}>
      {warnings.length > 0 ? (
        <View style={styles.warn}>
          <View style={styles.warnHead}>
            <Icon name="warn" color="#7A4F01" />
            <Text style={styles.warnTitle}>촬영 조건이 맞지 않아 점수가 정확하지 않을 수 있어요</Text>
          </View>
          {warnings.map((w) => <Text key={w} style={styles.warnText}>· {w}</Text>)}
          <Text style={styles.warnText}>다음엔 '촬영 가이드로 찍기'를 써 보세요.</Text>
        </View>
      ) : null}

      {a.result_video_url ? <SkeletonVideo url={a.result_video_url} /> : null}

      <Card title="고칠 점">
        {a.feedbacks.length === 0 ? <Text style={styles.sub}>잘하고 있어요! 지금처럼 치면 돼요</Text> : null}
        {a.feedbacks.map((f, i) => (
          <Pressable key={f.priority} onPress={() => { setSelected(i); setJoint(null); }}
            style={[styles.fb, joint === null && i === selected && f.highlight_joint !== null && styles.fbOn]}>
            <Text style={styles.fbNum}>{f.priority}</Text>
            <View style={{ flex: 1, gap: 3 }}>
              <Text style={styles.fbTitle}>{metricLabel(f.metric)}</Text>
              <Text style={styles.fbText}>{f.message}</Text>
            </View>
          </Pressable>
        ))}
        {highlight ? <Text style={styles.note}>항목을 누르면 아래 모범 동작에서 그 관절이 빨갛게 보여요</Text> : null}
      </Card>

      <View style={styles.demo}>
        <Text style={styles.demoTitle}>모범 동작</Text>
        <ReferenceDemo highlight={highlight} hand={user?.dominant_hand ?? 'right'} />
      </View>

      <Card title="지표 점수">
        {a.metrics.map((m) => <ScoreCard key={m.code} metric={m} />)}
      </Card>

      {joints.length > 0 ? (
        <JointDetail joints={joints} provisional={a.provisional === true} selected={joint} onSelect={setJoint} />
      ) : null}
    </Page>
  );
}

const RING = 210;

/** 총점: 테두리가 점수만큼 차오른다. */
function TotalScore({ score }: { score: number | null }) {
  const shown = useCountUp(score ?? 0);
  const r = RING / 2 - 9;
  const len = 2 * Math.PI * r;
  const color = scoreColorOnDark(score);
  return (
    <View style={styles.ring} accessible accessibilityLabel={score === null ? '총점 없음' : `총점 ${score}점`}>
      <Svg width={RING} height={RING} style={StyleSheet.absoluteFill}>
        <Circle cx={RING / 2} cy={RING / 2} r={r} stroke={C.forestLight} strokeWidth={16} fill="none" />
        {shown > 0 ? (
          <Circle cx={RING / 2} cy={RING / 2} r={r} stroke={color} strokeWidth={16} fill="none" strokeLinecap="round"
            strokeDasharray={[(len * Math.min(100, shown)) / 100, len]} transform={`rotate(-90 ${RING / 2} ${RING / 2})`} />
        ) : null}
      </Svg>
      <Text style={[styles.total, { color }]}>{score === null ? '-' : shown}</Text>
      <Text style={styles.totalUnit}>100점 만점</Text>
    </View>
  );
}

function ReferenceDemo({ highlight, hand }: { highlight: string | null; hand: 'right' | 'left' }) {
  const { ref, error } = useReferenceMotion();
  if (error) return <ErrorText message={error} />;
  if (!ref?.motion) return <BouncingBall shadow={C.forestDark} />;
  return <DemoPlayer motion={ref.motion} highlight={highlight} hand={hand} />;
}

function SkeletonVideo({ url }: { url: string }) {
  const player = useVideoPlayer(url, (p) => {
    p.loop = true;
    p.muted = true;
    p.play();
  });
  return (
    <Card title="내 스윙">
      <VideoView player={player} style={styles.video} contentFit="contain" nativeControls />
    </Card>
  );
}

const styles = StyleSheet.create({
  center: { textAlign: 'center', fontSize: 17, fontWeight: '700', color: C.text, marginTop: 8 },
  centerSub: { textAlign: 'center', fontSize: 14, color: C.sub },
  sub: { color: C.sub, fontSize: 15, lineHeight: 22 },
  note: { color: C.sub, fontSize: 13 },
  hero: { alignItems: 'center', paddingHorizontal: 16, paddingBottom: 14, gap: 4 },
  heroSub: { color: C.onDarkSub, fontSize: 14, textAlign: 'center' },
  ring: { width: RING, height: RING, alignItems: 'center', justifyContent: 'center', marginBottom: 10 },
  total: { ...DISPLAY, fontSize: 88, lineHeight: 100 },
  totalUnit: { fontSize: 14, color: C.onDarkSub },
  video: { width: '100%', aspectRatio: 9 / 16, maxHeight: 480, backgroundColor: '#000', borderRadius: 12 },
  fb: { flexDirection: 'row', gap: 14, borderRadius: 12, padding: 14, backgroundColor: C.bg },
  fbOn: { backgroundColor: C.dangerBg },
  fbNum: { ...DISPLAY, color: C.clay, fontSize: 34, lineHeight: 40 },
  fbTitle: { fontSize: 16, fontWeight: '700', color: C.text },
  fbText: { color: C.text, fontSize: 15, lineHeight: 22 },
  demo: { backgroundColor: C.forest, marginHorizontal: -16, padding: 16, gap: 12 },
  demoTitle: { ...DISPLAY, color: C.white, fontSize: 22, lineHeight: 28 },
  warn: { backgroundColor: '#FFE9A8', borderRadius: 16, padding: 16, gap: 5 },
  warnHead: { flexDirection: 'row', gap: 8 },
  warnTitle: { flex: 1, fontWeight: '700', color: '#7A4F01', fontSize: 15, lineHeight: 21 },
  warnText: { color: '#7A4F01', fontSize: 14 },
});
