/** 홈: 영상 분석, 기록, 모범 동작으로 가는 입구. */
import { StyleSheet, Text } from 'react-native';

import { Button, C, Card, Page } from '../components/ui';
import { useAppStore } from '../store/useAppStore';
import { levelLabel } from '../utils/labels';

export default function HomeScreen() {
  const { user, go, logout } = useAppStore();
  return (
    <Page title="홈" showBack={false}>
      <Card>
        <Text style={styles.hi}>안녕하세요, {user?.nickname || user?.email}님</Text>
        <Text style={styles.sub}>실력: {levelLabel(user?.skill_level)} · 치는 손: {user?.dominant_hand === 'left' ? '왼손' : '오른손'}</Text>
      </Card>
      <Card>
        <Text style={styles.h}>포핸드 스윙 분석</Text>
        <Text style={styles.sub}>옆에서 전신이 나오게 찍은 영상을 올리면 점수와 고칠 점을 알려드려요.</Text>
        <Button title="영상 올려서 분석하기" onPress={() => go({ name: 'upload' })} />
      </Card>
      <Button title="모범 동작 보기" kind="ghost" onPress={() => go({ name: 'demo' })} />
      <Button title="분석 기록" kind="ghost" onPress={() => go({ name: 'history' })} />
      <Button title="로그아웃" kind="ghost" onPress={logout} />
    </Page>
  );
}

const styles = StyleSheet.create({
  hi: { fontSize: 18, fontWeight: '600', color: C.text },
  h: { fontSize: 17, fontWeight: '700', color: C.text },
  sub: { color: C.sub, fontSize: 14 },
});
