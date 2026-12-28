/** 로그인 / 회원가입. 서버 주소도 여기서 바꿀 수 있다. */
import { useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, TextInput, type TextInputProps, useWindowDimensions, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { Api } from '../api/client';
import type { Level } from '../api/types';
import { BallHero } from '../components/art';
import Icon from '../components/Icon';
import { Button, C, Card, Chips, DISPLAY, ErrorText } from '../components/ui';
import { useAppStore } from '../store/useAppStore';
import { LEVEL_LABELS } from '../utils/labels';

export default function LoginScreen() {
  const { serverUrl, setServerUrl, setSession, notice, canReconnect, init } = useAppStore();
  const insets = useSafeAreaInsets();
  const { width } = useWindowDimensions();
  const heroH = insets.top + 300;
  const [mode, setMode] = useState<'login' | 'signup'>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [nickname, setNickname] = useState('');
  const [level, setLevel] = useState<Level>('beginner');
  const [hand, setHand] = useState<'right' | 'left'>('right');
  const [url, setUrl] = useState(serverUrl);
  const [showServer, setShowServer] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      await setServerUrl(url);
      const base = useAppStore.getState().serverUrl;
      const api = new Api(base);
      if (mode === 'signup') {
        await api.signup({
          email: email.trim(),
          password,
          nickname: nickname.trim() || undefined,
          skill_level: level,
          dominant_hand: hand,
        });
      }
      const { access_token } = await api.login(email.trim(), password);
      const user = await new Api(base, access_token).me();
      await setSession(access_token, user);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  const signup = mode === 'signup';
  return (
    <View style={styles.page}>
      <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ paddingBottom: insets.bottom + 24 }}>
        <View style={{ height: heroH, overflow: 'hidden' }}>
          <BallHero width={width} height={heroH} />
          <Text style={[styles.name, { top: insets.top + 34 }]} accessibilityRole="header">{'테니스\n자세\n코치'}</Text>
        </View>
        <View style={styles.body}>
          <Card title={signup ? '회원가입' : '로그인'}>
            <Field label="이메일" autoCapitalize="none" keyboardType="email-address" autoComplete="email"
              value={email} onChangeText={setEmail} />
            <Field label={signup ? '비밀번호 (8자 이상)' : '비밀번호'} secureTextEntry value={password} onChangeText={setPassword} />
            {signup ? (
              <>
                <Field label="닉네임 (선택)" value={nickname} onChangeText={setNickname} />
                <Text style={styles.label}>내 실력</Text>
                <Chips options={Object.entries(LEVEL_LABELS) as [Level, string][]} value={level} onChange={setLevel} />
                <Text style={styles.label}>치는 손</Text>
                <Chips options={[['right', '오른손'], ['left', '왼손']]} value={hand} onChange={setHand} />
              </>
            ) : null}
            <ErrorText message={error ?? notice} />
            {canReconnect ? <Button title="다시 연결하기" kind="ghost" onPress={() => void init()} /> : null}
            <Button title={signup ? '가입하고 시작' : '로그인'} onPress={submit} loading={busy}
              disabled={!email || password.length < (signup ? 8 : 1)} />
            <Pressable style={styles.switch} accessibilityRole="button"
              onPress={() => { setMode(signup ? 'login' : 'signup'); setError(null); }}>
              <Text style={styles.sub}>{signup ? '이미 계정이 있나요?' : '처음이신가요?'}</Text>
              <Text style={styles.link}>{signup ? '로그인' : '회원가입'}</Text>
            </Pressable>
          </Card>

          <Pressable onPress={() => setShowServer(!showServer)} style={styles.server} accessibilityRole="button">
            <Text style={styles.small}>서버 주소: {url}</Text>
            <Icon name={showServer ? 'up' : 'down'} color={C.sub} size={16} />
          </Pressable>
          {showServer ? (
            <Card>
              <Field label="서버 주소" autoCapitalize="none" value={url} onChangeText={setUrl} />
              <Text style={styles.small}>
                USB 연결 + adb reverse 를 쓰면 http://localhost:8000 그대로 두면 돼요.
              </Text>
            </Card>
          ) : null}
        </View>
      </ScrollView>
    </View>
  );
}

function Field({ label, ...input }: { label: string } & TextInputProps) {
  const [focus, setFocus] = useState(false);
  return (
    <View style={{ gap: 6 }}>
      <Text style={styles.label}>{label}</Text>
      <TextInput {...input} accessibilityLabel={label} style={[styles.input, focus && styles.inputOn]}
        onFocus={() => setFocus(true)} onBlur={() => setFocus(false)} />
    </View>
  );
}

const styles = StyleSheet.create({
  page: { flex: 1, backgroundColor: C.bg },
  name: { ...DISPLAY, position: 'absolute', left: 22, fontSize: 56, lineHeight: 62, color: C.white },
  body: { padding: 16, marginTop: -30, gap: 12 },
  input: {
    minHeight: 52, borderWidth: 2, borderColor: C.bg, borderRadius: 12, paddingHorizontal: 14, fontSize: 16,
    color: C.text, backgroundColor: C.bg,
  },
  inputOn: { borderColor: C.forest, backgroundColor: C.white },
  label: { fontSize: 14, fontWeight: '600', color: C.sub },
  switch: { flexDirection: 'row', justifyContent: 'center', alignItems: 'center', gap: 8, minHeight: 44 },
  sub: { color: C.sub, fontSize: 15 },
  link: { color: C.clay, fontSize: 15, fontWeight: '700', textDecorationLine: 'underline' },
  server: { flexDirection: 'row', gap: 6, alignItems: 'center', justifyContent: 'center', minHeight: 44 },
  small: { color: C.sub, fontSize: 13, lineHeight: 19 },
});
