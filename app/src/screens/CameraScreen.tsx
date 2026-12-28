/**
 * 실시간 촬영 가이드 (F1).
 *
 * 1. 카메라 화면을 0.7초마다 작은 사진으로 찍어 서버에 보내 전신·측면·거리를 판정받는다.
 * 2. 폰 가속도 센서로 수평·흔들림을 본다.
 * 3. 5가지가 모두 통과하면 테두리가 초록색이 되고 3초 뒤 자동으로 녹화 (5초).
 * 4. 녹화가 끝나면 바로 올려서 분석 → 결과 화면.
 * 멀리 서 있는 사람도 알 수 있게 안내를 소리로도 읽어 준다.
 */
import { CameraView, useCameraPermissions } from 'expo-camera';
import { useKeepAwake } from 'expo-keep-awake';
import { Accelerometer } from 'expo-sensors';
import * as Speech from 'expo-speech';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Linking, Pressable, StyleSheet, Text, useWindowDimensions, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import type { SetupCheckOut } from '../api/types';
import {
  type Accel,
  allOk,
  buildGuide,
  firstMessage,
  type GuideItem,
  phoneTilt,
  pickPictureSize,
  setupSummary,
  shakiness,
} from '../camera/setupChecker';
import Icon from '../components/Icon';
import SkeletonOverlay from '../components/SkeletonOverlay';
import { Button, C, Card, DISPLAY, ErrorText, Page } from '../components/ui';
import { currentScreen, useAppStore } from '../store/useAppStore';

const CHECK_INTERVAL_MS = 700;
const COUNTDOWN_SEC = 3;
const RECORD_SEC = 5;
const SPEAK_GAP_MS = 3500;

type Phase = 'checking' | 'countdown' | 'recording' | 'uploading' | 'failed';

function say(text: string) {
  Speech.stop();
  Speech.speak(text, { language: 'ko-KR', rate: 1.05 });
}

export default function CameraScreen() {
  useKeepAwake();
  const { api, replaceFrom, back } = useAppStore();
  const [me] = useState(currentScreen);
  const [permission, requestPermission] = useCameraPermissions();
  const { width } = useWindowDimensions();
  const camH = (width * 4) / 3; // 카메라 사진 비율 3:4 (세로)

  const camRef = useRef<CameraView>(null);
  const [ready, setReady] = useState(false);
  const [pictureSize, setPictureSize] = useState<string | undefined>();
  const [phase, setPhase] = useState<Phase>('checking');
  const phaseRef = useRef<Phase>('checking');
  const [count, setCount] = useState(COUNTDOWN_SEC);
  const [items, setItems] = useState<GuideItem[]>([]);
  const [pose, setPose] = useState<SetupCheckOut | null>(null);
  const [step, setStep] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [videoUri, setVideoUri] = useState<string | null>(null); // 올리지 못한 영상 (다시 올리기용)
  const [debug, setDebug] = useState('');
  const [mode, setMode] = useState<'picture' | 'video'>('picture');

  const poseRef = useRef<{ result: SetupCheckOut | null; at: number }>({ result: null, at: 0 });
  const accelRef = useRef<Accel[]>([]);
  const spokenRef = useRef<{ text: string; at: number }>({ text: '', at: 0 });
  const summaryRef = useRef<Record<string, unknown> | null>(null);

  const setPhaseBoth = useCallback((p: Phase) => {
    phaseRef.current = p;
    setPhase(p);
  }, []);

  // 화면을 나가면 말하던 것 멈춤
  useEffect(() => () => void Speech.stop(), []);

  // 가속도 센서 (20번/초)
  useEffect(() => {
    Accelerometer.setUpdateInterval(50);
    const sub = Accelerometer.addListener(({ x, y, z }) => {
      const now = Date.now();
      const buf = accelRef.current;
      buf.push({ x, y, z, t: now });
      while (buf.length > 0 && now - buf[0].t > 2000) buf.shift();
    });
    return () => sub.remove();
  }, []);

  // 카메라 준비되면 검사용 사진 크기 고르기
  const onReady = useCallback(async () => {
    setReady(true);
    if (pictureSize) return;
    try {
      const sizes = (await camRef.current?.getAvailablePictureSizesAsync()) ?? [];
      setPictureSize(pickPictureSize(sizes));
    } catch {
      // 기본 크기로
    }
  }, [pictureSize]);

  // 1) 사진 찍어 서버 판정 (checking·countdown 동안 반복)
  useEffect(() => {
    if (!ready) return;
    let stop = false;
    let failCount = 0;
    (async () => {
      while (!stop) {
        const started = Date.now();
        if (phaseRef.current === 'checking' || phaseRef.current === 'countdown') {
          try {
            const pic = await camRef.current?.takePictureAsync({ quality: 0.5, shutterSound: false });
            if (pic && !stop) {
              const result = await api().setupCheck(pic.uri);
              poseRef.current = { result, at: Date.now() };
              setPose(result);
              failCount = 0;
              setError(null);
            }
          } catch (e) {
            failCount += 1;
            if (failCount >= 3 && !stop) setError(e instanceof Error ? e.message : String(e));
          }
        }
        const wait = CHECK_INTERVAL_MS - (Date.now() - started);
        await new Promise((r) => setTimeout(r, Math.max(100, wait)));
      }
    })();
    return () => {
      stop = true;
    };
  }, [ready, api]);

  // 2) 0.25초마다 5가지 조건 계산, 안내 말하기, 카운트다운 시작·취소
  useEffect(() => {
    const id = setInterval(() => {
      const now = Date.now();
      const buf = accelRef.current;
      const latest = buf.length ? buf[buf.length - 1] : null;
      const shake = shakiness(buf, now);
      const g = buildGuide(poseRef.current.result, now - poseRef.current.at, latest, shake);
      setItems(g);
      if (latest) {
        const t = phoneTilt(latest);
        setDebug(`기울기 ${t.roll.toFixed(1)}°/${t.pitch.toFixed(1)}° · 흔들림 ${shake?.toFixed(3) ?? '-'}`);
      }

      const ph = phaseRef.current;
      if (ph === 'checking') {
        if (allOk(g)) {
          summaryRef.current = setupSummary(poseRef.current.result, g);
          setCount(COUNTDOWN_SEC);
          setPhaseBoth('countdown');
          say('좋아요. 3초 뒤에 녹화를 시작해요');
          spokenRef.current = { text: '', at: now };
          return;
        }
        const msg = firstMessage(g);
        const last = spokenRef.current;
        if (msg && (msg !== last.text || now - last.at > SPEAK_GAP_MS) && now - last.at > 1500) {
          say(msg);
          spokenRef.current = { text: msg, at: now };
        }
      } else if (ph === 'countdown' && !allOk(g)) {
        // 카운트다운 중에 조건이 깨지면 다시 처음부터
        setPhaseBoth('checking');
        say('다시 맞춰 볼게요');
        spokenRef.current = { text: '', at: now };
      }
    }, 250);
    return () => clearInterval(id);
  }, [setPhaseBoth]);

  // 3) 카운트다운 → 녹화
  useEffect(() => {
    if (phase !== 'countdown') return;
    if (count <= 0) {
      void startRecording();
      return;
    }
    const id = setTimeout(() => {
      if (phaseRef.current !== 'countdown') return;
      if (count - 1 > 0) say(String(count - 1));
      setCount(count - 1);
    }, 1000);
    return () => clearTimeout(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [phase, count]);

  async function startRecording() {
    const cam = camRef.current;
    if (!cam) return;
    setError(null);
    setVideoUri(null);
    if (!summaryRef.current || phaseRef.current === 'checking') {
      // '그냥 바로 찍기'로 조건 통과 없이 찍을 때도 그때 상태를 남긴다
      summaryRef.current = setupSummary(poseRef.current.result, items);
    }
    setPhaseBoth('recording');
    // 사진 찍기와 동영상 녹화는 같은 카메라 모드에서 못 해서, 녹화 직전에 동영상 모드로 바꾼다
    setMode('video');
    await new Promise((r) => setTimeout(r, 1000));
    if (currentScreen() !== me) return; // 그사이 나감
    say('시작! 스윙하세요');
    try {
      const video = await cam.recordAsync({ maxDuration: RECORD_SEC });
      if (currentScreen() !== me) return; // 녹화 중에 나갔으면 올리지 않는다
      setMode('picture');
      if (!video?.uri) throw new Error('녹화된 영상이 없어요');
      say('녹화 끝. 분석할게요');
      await upload(video.uri);
    } catch (e) {
      if (currentScreen() !== me) return;
      setMode('picture');
      setError(e instanceof Error ? e.message : String(e));
      setPhaseBoth('failed');
    }
  }

  async function upload(uri: string) {
    setPhaseBoth('uploading');
    setError(null);
    setVideoUri(uri);
    try {
      const analysis = await api().uploadAndAnalyze(uri, 'swing.mp4', (s, p) =>
        setStep(p !== undefined ? `${s} ${Math.round(p * 100)}%` : s), {
        source: 'camera',
        setupCheck: summaryRef.current,
      });
      replaceFrom(me, { name: 'result', analysisId: analysis.id });
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setStep(null);
      setPhaseBoth('failed'); // 찍은 영상을 버리지 않고 다시 올릴 수 있게
    }
  }

  if (!permission) return <Page title="촬영"><Text style={styles.sub}>카메라 준비 중…</Text></Page>;
  if (!permission.granted) {
    return (
      <Page title="촬영">
        <Card title="카메라를 켜 주세요">
        <Text style={styles.sub}>스윙을 찍으려면 카메라 권한이 필요해요.</Text>
        {permission.canAskAgain ? (
          <Button title="카메라 허용하기" onPress={requestPermission} />
        ) : (
          <>
            <Text style={styles.sub}>휴대폰 설정에서 카메라를 허용해 주세요.</Text>
            <Button title="설정 열기" onPress={() => void Linking.openSettings()} />
            <Button title="다시 확인" kind="ghost" onPress={requestPermission} />
          </>
        )}
        </Card>
      </Page>
    );
  }

  const passed = items.length > 0 && allOk(items);
  const borderColor = phase === 'recording' ? '#E5262B' : passed || phase === 'countdown' ? '#2FBF5B' : '#FFC02E';
  const banner =
    phase === 'countdown' ? `${count}`
      : phase === 'recording' ? '녹화 중! 스윙하세요'
        : phase === 'uploading' ? step ?? '올리는 중…'
          : phase === 'failed' ? (videoUri ? '영상을 올리지 못했어요' : '녹화하지 못했어요')
            : firstMessage(items) ?? '좋아요!';

  return (
    <SafeAreaView style={styles.safe} edges={['top', 'bottom']}>
      <View style={{ width, height: camH }}>
        <CameraView
          ref={camRef}
          style={StyleSheet.absoluteFill}
          facing="back"
          mode={mode}
          mute
          animateShutter={false}
          pictureSize={pictureSize}
          onCameraReady={onReady}
          onMountError={(e) => setError(e.message)}
        />
        {(phase === 'checking' || phase === 'countdown') && pose?.landmarks ? (
          <SkeletonOverlay landmarks={pose.landmarks} width={width} height={camH} />
        ) : null}
        <View pointerEvents="none" style={[styles.border, { borderColor }]} />
        <View style={styles.bannerBox} pointerEvents="none">
          <Text style={[styles.banner, phase === 'countdown' && styles.countdown]}>{banner}</Text>
        </View>
      </View>

      <View style={styles.panel}>
        <View style={styles.chips}>
          {items.map((it) => (
            <View key={it.code} style={[styles.chip, { backgroundColor: it.ok ? C.ball : C.forestLight }]}
              accessible accessibilityLabel={`${it.label} ${it.ok ? '통과' : '아직'}`}>
              <Icon name={it.ok ? 'check' : 'close'} color={it.ok ? C.text : '#FF9C8C'} size={16} width={3.4} />
              <Text style={[styles.chipText, { color: it.ok ? C.text : C.white }]}>{it.label}</Text>
            </View>
          ))}
        </View>
        <Text style={styles.debug}>{debug}</Text>
        <ErrorText message={error} />
        <View style={styles.row}>
          {phase === 'recording' ? (
            <Pressable style={styles.smallBtn} onPress={() => camRef.current?.stopRecording()}>
              <Text style={styles.smallBtnText}>녹화 멈추기</Text>
            </Pressable>
          ) : null}
          {phase === 'failed' && videoUri ? (
            <Pressable style={styles.smallBtn} onPress={() => void upload(videoUri)}>
              <Text style={styles.smallBtnText}>다시 올리기</Text>
            </Pressable>
          ) : null}
          {phase === 'failed' ? (
            <Pressable style={styles.smallBtn} onPress={() => { setError(null); setPhaseBoth('checking'); }}>
              <Text style={styles.smallBtnText}>다시 찍기</Text>
            </Pressable>
          ) : null}
          {phase === 'checking' ? (
            <Pressable style={styles.smallBtn} onPress={() => void startRecording()}>
              <Text style={styles.smallBtnText}>그냥 바로 찍기</Text>
            </Pressable>
          ) : null}
          <Pressable style={[styles.smallBtn, styles.exitBtn]} onPress={back} disabled={phase === 'uploading'}>
            <Text style={[styles.smallBtnText, { color: C.white }]}>나가기</Text>
          </Pressable>
        </View>
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: C.forestDark },
  border: { position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, borderWidth: 10 },
  bannerBox: { position: 'absolute', top: 24, left: 20, right: 20, alignItems: 'center' },
  banner: {
    ...DISPLAY, color: C.white, fontSize: 26, lineHeight: 34, textAlign: 'center', overflow: 'hidden',
    backgroundColor: 'rgba(10,44,33,0.82)', paddingHorizontal: 18, paddingVertical: 10, borderRadius: 14,
  },
  countdown: { fontSize: 120, lineHeight: 140, paddingHorizontal: 40, color: C.ball },
  panel: { flex: 1, padding: 14, gap: 10 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 7 },
  chip: { flexDirection: 'row', alignItems: 'center', gap: 5, paddingHorizontal: 12, minHeight: 34, borderRadius: 17 },
  chipText: { fontSize: 14, fontWeight: '700' },
  debug: { color: C.onDarkSub, fontSize: 12 },
  sub: { color: C.sub, fontSize: 15, lineHeight: 22 },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  smallBtn: { minHeight: 46, justifyContent: 'center', borderRadius: 23, paddingHorizontal: 20, backgroundColor: C.white },
  exitBtn: { backgroundColor: C.forestLight },
  smallBtnText: { color: C.text, fontSize: 15, fontWeight: '700' },
});
