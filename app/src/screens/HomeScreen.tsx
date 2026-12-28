/** 홈: 촬영, 영상 분석, 기록, 모범 동작으로 가는 입구. 실력·치는 손도 여기서 바꾼다. */
import { type ReactNode, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, useWindowDimensions, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Svg, { Circle, Line, Polyline } from 'react-native-svg';

import type { Level } from '../api/types';
import { SwingHero, SwingStill } from '../components/art';
import { Button, C, Card, Chips, DISPLAY, ErrorText } from '../components/ui';
import { useAppStore } from '../store/useAppStore';
import { LEVEL_LABELS, levelLabel } from '../utils/labels';

export default function HomeScreen() {
  const { api, user, go, logout, setUser } = useAppStore();
  const insets = useSafeAreaInsets();
  const { width } = useWindowDimensions();
  const tileW = (width - 32 - 12) / 2;
  const left = user?.dominant_hand === 'left';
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

  const name = user?.nickname || user?.email;
  return (
    <View style={styles.page}>
      <ScrollView contentContainerStyle={{ paddingBottom: insets.bottom + 24 }}>
        <View style={{ backgroundColor: C.clay }}>
          <SwingHero width={width} height={insets.top + 392} floor={insets.top + 272} mirror={left} />
          <View style={[styles.heroText, { top: insets.top + 16 }]} pointerEvents="none">
            <Text style={styles.hi} numberOfLines={1}>안녕하세요, {name}님</Text>
            <Text style={styles.title} accessibilityRole="header">포핸드 스윙 분석</Text>
          </View>
          <View style={styles.cta}>
            <Text style={styles.ctaText}>옆에서 전신이 나오게 찍으면 점수와 고칠 점을 알려드려요.</Text>
            <Button title="촬영 가이드로 찍기" icon="camera" kind="ball" onPress={() => go({ name: 'camera' })} />
            <Button title="갤러리 영상 올리기" icon="film" kind="ghostDark" onPress={() => go({ name: 'upload' })} />
          </View>
        </View>

        <View style={styles.body}>
          <View style={styles.tiles}>
            <Tile title="모범 동작" sub="프로 스윙 따라 보기" color={C.forest} fg={C.white} subFg={C.onDarkSub}
              onPress={() => go({ name: 'demo' })}>
              <SwingStill width={tileW} height={118} frame={27} mirror={left} scale={29} />
            </Tile>
            <Tile title="기록" sub="점수 변화 보기" color={C.ball} fg={C.text} subFg="#3C4A20"
              onPress={() => go({ name: 'history' })}>
              <TrendArt width={tileW} height={118} />
            </Tile>
          </View>

          <Card>
            <View style={styles.profile}>
              <Fact label="실력" value={levelLabel(user?.skill_level)} />
              <Fact label="치는 손" value={left ? '왼손' : '오른손'} />
              <Pressable onPress={() => setEditing(!editing)} style={styles.edit} accessibilityRole="button"
                accessibilityLabel={editing ? '닫기' : '실력·치는 손 바꾸기'}>
                <Text style={styles.editText}>{editing ? '닫기' : '바꾸기'}</Text>
              </Pressable>
            </View>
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

          <Pressable onPress={logout} style={styles.logout} accessibilityRole="button">
            <Text style={styles.logoutText}>로그아웃</Text>
          </Pressable>
        </View>
      </ScrollView>
    </View>
  );
}

function Tile({ title, sub, color, fg, subFg, onPress, children }: {
  title: string; sub: string; color: string; fg: string; subFg: string; onPress: () => void; children: ReactNode;
}) {
  return (
    <Pressable onPress={onPress} accessibilityRole="button"
      style={({ pressed }) => [styles.tile, { backgroundColor: color }, pressed && { transform: [{ scale: 0.97 }] }]}>
      <View style={styles.tileText}>
        <Text style={[styles.tileTitle, { color: fg }]}>{title}</Text>
        <Text style={[styles.tileSub, { color: subFg }]}>{sub}</Text>
      </View>
      {children}
    </Pressable>
  );
}

/** 기록 타일의 장식 그림 (실제 점수가 아니다). */
function TrendArt({ width: w, height: h }: { width: number; height: number }) {
  const pts = [[0.12, 0.78], [0.34, 0.58], [0.54, 0.66], [0.78, 0.3]].map(([x, y]) => [x * w, y * h]);
  return (
    <Svg width={w} height={h}>
      <Line x1={0} x2={w} y1={h - 6} y2={h - 6} stroke={C.white} strokeWidth={5} />
      <Polyline points={pts.map((p) => p.join(',')).join(' ')} fill="none" stroke={C.forest} strokeWidth={7}
        strokeLinejoin="round" strokeLinecap="round" />
      {pts.map((p, i) => (
        <Circle key={i} cx={p[0]} cy={p[1]} r={i === 3 ? 13 : 8} fill={i === 3 ? C.clay : C.white} stroke={C.forest} strokeWidth={5} />
      ))}
    </Svg>
  );
}

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <View style={{ gap: 1 }}>
      <Text style={styles.sub}>{label}</Text>
      <Text style={styles.fact}>{value}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  page: { flex: 1, backgroundColor: C.bg },
  heroText: { position: 'absolute', left: 20, right: 20 },
  hi: { color: C.onDarkSub, fontSize: 16, fontWeight: '600' },
  title: { ...DISPLAY, color: C.white, fontSize: 38, lineHeight: 48 },
  cta: { paddingHorizontal: 20, paddingBottom: 24, gap: 10 },
  ctaText: { color: C.white, fontSize: 15, lineHeight: 22, marginBottom: 4 },
  body: { padding: 16, gap: 14 },
  tiles: { flexDirection: 'row', gap: 12 },
  tile: { flex: 1, borderRadius: 18, overflow: 'hidden' },
  tileText: { paddingHorizontal: 16, paddingTop: 15 },
  tileTitle: { ...DISPLAY, fontSize: 23, lineHeight: 30 },
  tileSub: { fontSize: 13 },
  profile: { flexDirection: 'row', alignItems: 'center', gap: 28 },
  fact: { ...DISPLAY, fontSize: 20, lineHeight: 26, color: C.text },
  edit: { marginLeft: 'auto', minHeight: 44, justifyContent: 'center', paddingHorizontal: 16, borderRadius: 22, backgroundColor: C.bg },
  editText: { color: C.forest, fontSize: 15, fontWeight: '700' },
  sub: { color: C.sub, fontSize: 13 },
  logout: { alignSelf: 'center', minHeight: 44, justifyContent: 'center', paddingHorizontal: 20 },
  logoutText: { color: C.sub, fontSize: 14, textDecorationLine: 'underline' },
});
