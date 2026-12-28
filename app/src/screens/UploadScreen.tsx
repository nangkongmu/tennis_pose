/** 업로드 분석 (F2): 갤러리에서 영상 고르기 → 서버로 올리기 → 결과 화면으로. */
import * as ImagePicker from 'expo-image-picker';
import { useState } from 'react';
import { StyleSheet, Text, useWindowDimensions, View } from 'react-native';

import Icon from '../components/Icon';
import { BouncingBall, SwingStill } from '../components/art';
import { Button, C, Card, ErrorText, Page } from '../components/ui';
import { currentScreen, useAppStore } from '../store/useAppStore';

type Picked = { uri: string; name: string; duration: number | null };

export default function UploadScreen() {
  const { api, replaceFrom, user } = useAppStore();
  const { width } = useWindowDimensions();
  const [me] = useState(currentScreen);
  const [picked, setPicked] = useState<Picked | null>(null);
  const [step, setStep] = useState<string | null>(null);
  const [progress, setProgress] = useState<number | undefined>();
  const [error, setError] = useState<string | null>(null);

  async function pick() {
    setError(null);
    const res = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['videos'], quality: 1 });
    if (res.canceled || res.assets.length === 0) return;
    const a = res.assets[0];
    setPicked({
      uri: a.uri,
      name: a.fileName ?? a.uri.split('/').pop() ?? 'swing.mp4',
      duration: a.duration ? a.duration / 1000 : null,
    });
  }

  async function upload() {
    if (!picked) return;
    setError(null);
    try {
      const analysis = await api().uploadAndAnalyze(picked.uri, picked.name, (s, p) => {
        setStep(s);
        setProgress(p);
      });
      replaceFrom(me, { name: 'result', analysisId: analysis.id });
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setStep(null);
    }
  }

  const busy = step !== null;
  return (
    <Page title="영상 분석" hero={(
      <View style={styles.hero}>
        <View style={styles.tips}>
          <Text style={styles.heroTitle}>이런 영상이 좋아요</Text>
          {['옆(측면)에서 찍은 포핸드 1번', '머리부터 발끝까지 화면 안에', '폰은 고정, 길이는 3~10초'].map((t) => (
            <View key={t} style={styles.tipRow}>
              <Icon name="check" color={C.ball} size={18} width={3.4} />
              <Text style={styles.tip}>{t}</Text>
            </View>
          ))}
        </View>
        <SwingStill width={width - 32 - 210} height={150} frame={20} scale={39} trail={false} mirror={user?.dominant_hand === 'left'} />
      </View>
    )}>
      <Card title={busy ? '분석 준비 중' : '내 영상'}>
        <View style={styles.file}>
          <Icon name="film" color={picked ? C.clay : C.sub} size={28} />
          <View style={{ flex: 1 }}>
            <Text style={[styles.fileName, !picked && { color: C.sub }]} numberOfLines={2}>
              {picked ? picked.name : '아직 고른 영상이 없어요'}
            </Text>
            {picked?.duration ? <Text style={styles.sub}>{picked.duration.toFixed(1)}초</Text> : null}
          </View>
        </View>
        {busy ? (
          <View style={styles.stepBox}>
            <BouncingBall />
            <Text style={styles.step}>
              {step}
              {progress !== undefined ? ` ${Math.round(progress * 100)}%` : ''}
            </Text>
            {progress !== undefined ? (
              <View style={styles.bar}><View style={[styles.fill, { width: `${Math.round(progress * 100)}%` }]} /></View>
            ) : null}
          </View>
        ) : (
          <>
            <Button title={picked ? '다른 영상 고르기' : '갤러리에서 영상 고르기'} kind={picked ? 'ghost' : 'primary'} onPress={pick} />
            {picked ? <Button title="분석 시작" onPress={upload} /> : null}
          </>
        )}
        <ErrorText message={error} />
      </Card>
    </Page>
  );
}

const styles = StyleSheet.create({
  hero: { flexDirection: 'row', paddingHorizontal: 16, alignItems: 'flex-end' },
  tips: { width: 210, gap: 7, paddingBottom: 14 },
  heroTitle: { color: C.white, fontSize: 16, fontWeight: '700', marginBottom: 2 },
  tipRow: { flexDirection: 'row', gap: 7 },
  tip: { flex: 1, color: C.white, fontSize: 14, lineHeight: 20 },
  file: { flexDirection: 'row', gap: 12, alignItems: 'center', backgroundColor: C.bg, borderRadius: 12, padding: 14 },
  fileName: { color: C.text, fontSize: 15, fontWeight: '600' },
  sub: { color: C.sub, fontSize: 13 },
  stepBox: { gap: 12, paddingTop: 6 },
  step: { color: C.text, fontSize: 15, fontWeight: '600', textAlign: 'center' },
  bar: { height: 10, backgroundColor: C.bg, borderRadius: 5, overflow: 'hidden' },
  fill: { height: 10, backgroundColor: C.clay },
});
