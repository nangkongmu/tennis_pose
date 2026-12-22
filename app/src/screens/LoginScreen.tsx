/** 로그인 / 회원가입. 서버 주소도 여기서 바꿀 수 있다. */
import { useState } from 'react';
import { Pressable, StyleSheet, Text, TextInput } from 'react-native';

import { Api } from '../api/client';
import type { Level } from '../api/types';
import { Button, C, Card, Chips, ErrorText, Page } from '../components/ui';
import { useAppStore } from '../store/useAppStore';
import { LEVEL_LABELS } from '../utils/labels';

export default function LoginScreen() {
  const { serverUrl, setServerUrl, setSession, notice, canReconnect, init } = useAppStore();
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
    <Page title={signup ? '회원가입' : '로그인'}>
      <Text style={styles.hello}>🎾 테니스 자세 코치</Text>
      <Card>
        <TextInput style={styles.input} placeholder="이메일" autoCapitalize="none" keyboardType="email-address"
          value={email} onChangeText={setEmail} />
        <TextInput style={styles.input} placeholder="비밀번호 (8자 이상)" secureTextEntry
          value={password} onChangeText={setPassword} />
        {signup ? (
          <>
            <TextInput style={styles.input} placeholder="닉네임 (선택)" value={nickname} onChangeText={setNickname} />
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
        <Pressable onPress={() => { setMode(signup ? 'login' : 'signup'); setError(null); }}>
          <Text style={styles.link}>{signup ? '이미 계정이 있어요 → 로그인' : '처음이에요 → 회원가입'}</Text>
        </Pressable>
      </Card>

      <Pressable onPress={() => setShowServer(!showServer)}>
        <Text style={styles.small}>서버 주소: {url} {showServer ? '▲' : '▼'}</Text>
      </Pressable>
      {showServer ? (
        <Card>
          <TextInput style={styles.input} autoCapitalize="none" value={url} onChangeText={setUrl} />
          <Text style={styles.small}>
            USB 연결 + adb reverse 를 쓰면 http://localhost:8000 그대로 두면 돼요.
          </Text>
        </Card>
      ) : null}
    </Page>
  );
}

const styles = StyleSheet.create({
  hello: { fontSize: 24, fontWeight: '700', textAlign: 'center', marginVertical: 16, color: C.text },
  input: { borderWidth: 1, borderColor: C.line, borderRadius: 8, padding: 12, fontSize: 16, backgroundColor: '#fff' },
  label: { fontSize: 14, color: C.sub, marginTop: 4 },
  link: { color: C.primary, textAlign: 'center', paddingVertical: 8 },
  small: { color: C.sub, fontSize: 13, textAlign: 'center' },
});
