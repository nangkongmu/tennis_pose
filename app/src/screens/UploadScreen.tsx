/** 업로드 분석 (F2): 갤러리에서 영상 고르기 → 서버로 올리기 → 결과 화면으로. */
import * as ImagePicker from 'expo-image-picker';
import { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { Button, C, Card, ErrorText, Page } from '../components/ui';
import { currentScreen, useAppStore } from '../store/useAppStore';

type Picked = { uri: string; name: string; duration: number | null };

export default function UploadScreen() {
  const { api, replaceFrom } = useAppStore();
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
    <Page title="영상 분석">
      <Card>
        <Text style={styles.h}>이런 영상이 좋아요</Text>
        <Text style={styles.tip}>• 옆(측면)에서 찍은 포핸드 1번</Text>
        <Text style={styles.tip}>• 머리부터 발끝까지 화면 안에</Text>
        <Text style={styles.tip}>• 폰은 고정, 길이는 3~10초</Text>
      </Card>
      <Card>
        {picked ? (
          <Text style={styles.file}>
            고른 영상: {picked.name}
            {picked.duration ? ` (${picked.duration.toFixed(1)}초)` : ''}
          </Text>
        ) : (
          <Text style={styles.file}>아직 고른 영상이 없어요</Text>
        )}
        <Button title={picked ? '다른 영상 고르기' : '갤러리에서 영상 고르기'} kind="ghost" onPress={pick} disabled={busy} />
        <Button title="분석 시작" onPress={upload} disabled={!picked} loading={busy} />
        {busy ? (
          <View style={styles.stepBox}>
            <Text style={styles.step}>
              {step}
              {progress !== undefined ? ` ${Math.round(progress * 100)}%` : ''}
            </Text>
            {progress !== undefined ? (
              <View style={styles.bar}><View style={[styles.fill, { width: `${Math.round(progress * 100)}%` }]} /></View>
            ) : null}
          </View>
        ) : null}
        <ErrorText message={error} />
      </Card>
    </Page>
  );
}

const styles = StyleSheet.create({
  h: { fontSize: 16, fontWeight: '700', color: C.text },
  tip: { color: C.sub, fontSize: 14 },
  file: { color: C.text, fontSize: 14 },
  stepBox: { gap: 6 },
  step: { color: C.sub, textAlign: 'center' },
  bar: { height: 6, backgroundColor: C.line, borderRadius: 3, overflow: 'hidden' },
  fill: { height: 6, backgroundColor: C.primary },
});
