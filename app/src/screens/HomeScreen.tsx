/** 홈: 촬영, 영상 분석, 기록, 모범 동작으로 가는 입구. 실력·치는 손도 여기서 바꾼다. */
import { useState } from 'react';
import { Pressable, StyleSheet, Text } from 'react-native';

import type { Level } from '../api/types';
import { Button, C, Card, Chips, ErrorText, Page } from '../components/ui';
import { useAppStore } from '../store/useAppStore';
import { LEVEL_LABELS, levelLabel } from '../utils/labels';

export default function HomeScreen() {
  const { api, user, go, logout, setUser } = useAppStore();
  const [editing, setEditing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function save(change: { skill_level?: Level; dominant_hand?: 'right' | 'left' }) {
    setError(null);
    try {
      setUser(await api().updateMe(change));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  return (
    <Page title="홈" showBack={false}>
      <Card>
        <Text style={styles.hi}>안녕하세요, {user?.nickname || user?.email}님</Text>
        <Text style={styles.sub}>실력: {levelLabel(user?.skill_level)} · 치는 손: {user?.dominant_hand === 'left' ? '왼손' : '오른손'}</Text>
        <Pressable onPress={() => setEditing(!editing)} hitSlop={8}>
          <Text style={styles.link}>{editing ? '닫기' : '실력·치는 손 바꾸기'}</Text>
        </Pressable>
        {editing ? (
          <>
            <Chips options={Object.entries(LEVEL_LABELS) as [Level, string][]} value={user?.skill_level ?? null}
              onChange={(v) => void save({ skill_level: v })} />
            <Chips options={[['right', '오른손'], ['left', '왼손']]} value={user?.dominant_hand ?? 'right'}
              onChange={(v) => void save({ dominant_hand: v })} />
            <Text style={styles.sub}>다음 분석부터 적용돼요.</Text>
          </>
        ) : null}
        <ErrorText message={error} />
      </Card>
      <Card>
        <Text style={styles.h}>포핸드 스윙 분석</Text>
        <Text style={styles.sub}>옆에서 전신이 나오게 찍으면 점수와 고칠 점을 알려드려요.</Text>
        <Button title="촬영 가이드로 찍기" onPress={() => go({ name: 'camera' })} />
        <Button title="갤러리 영상 올리기" kind="ghost" onPress={() => go({ name: 'upload' })} />
      </Card>
      <Button title="모범 동작 보기" kind="ghost" onPress={() => go({ name: 'demo' })} />
      <Button title="기록·점수 변화" kind="ghost" onPress={() => go({ name: 'history' })} />
      <Button title="로그아웃" kind="ghost" onPress={logout} />
    </Page>
  );
}

const styles = StyleSheet.create({
  hi: { fontSize: 18, fontWeight: '600', color: C.text },
  h: { fontSize: 17, fontWeight: '700', color: C.text },
  sub: { color: C.sub, fontSize: 14 },
  link: { color: C.primary, fontSize: 14, fontWeight: '600' },
});
