/** 관절별 세부 분석: 구간(백스윙·임팩트·팔로스루)을 고르면 관절 12곳의 각도를 기준과 비교해 보여준다. */
import { useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import type { JointOut, JointPhase } from '../api/types';
import { JOINT_PHASES, jointStatus, jointValueText } from '../utils/joints';
import { C, Card } from './ui';

export default function JointDetail({ joints, provisional, selected, onSelect }: {
  joints: JointOut[];
  provisional: boolean;
  selected: string | null;
  onSelect: (code: string | null) => void;
}) {
  const [phase, setPhase] = useState<JointPhase>('impact');
  return (
    <Card>
      <Text style={styles.h}>관절별 자세히 보기</Text>
      <View style={styles.tabs}>
        {JOINT_PHASES.map((p) => (
          <Pressable key={p.code} onPress={() => setPhase(p.code)} style={[styles.tab, phase === p.code && styles.tabOn]}>
            <Text style={[styles.tabText, phase === p.code && styles.tabTextOn]}>{p.label}</Text>
          </Pressable>
        ))}
      </View>
      {joints.map((j) => {
        const cell = j.phases[phase];
        const s = jointStatus(cell);
        const on = selected === j.code;
        return (
          <Pressable key={j.code} onPress={() => onSelect(on ? null : j.code)} style={[styles.row, on && styles.rowOn]}>
            <View style={styles.top}>
              <Text style={styles.name}>{j.name}</Text>
              <Text style={[styles.status, { color: s.color }]}>{s.label}</Text>
            </View>
            <Text style={styles.sub}>{jointValueText(cell)}</Text>
          </Pressable>
        );
      })}
      <Text style={styles.note}>
        총점에는 들어가지 않아요. 관절을 누르면 위 모범 동작에서 빨갛게 보여요.
        {provisional ? '\n※ 정면 영상으로 만든 임시 기준이라, 옆에서 찍은 영상은 다르게 나올 수 있어요.'
          : '\n기준은 알카라스 스윙 2개로 만들어서 아직 넉넉하지 않아요. 참고로 봐 주세요.'}
      </Text>
    </Card>
  );
}

const styles = StyleSheet.create({
  h: { fontSize: 17, fontWeight: '700', color: C.text },
  tabs: { flexDirection: 'row', gap: 6 },
  tab: { paddingHorizontal: 12, paddingVertical: 6, borderRadius: 14, borderWidth: 1, borderColor: C.line },
  tabOn: { backgroundColor: C.primary, borderColor: C.primary },
  tabText: { color: C.sub, fontSize: 13 },
  tabTextOn: { color: '#fff', fontWeight: '600' },
  row: { borderRadius: 8, borderWidth: 1, borderColor: C.line, padding: 10, gap: 2 },
  rowOn: { borderColor: C.danger, backgroundColor: '#FCE8E6' },
  top: { flexDirection: 'row', justifyContent: 'space-between' },
  name: { fontSize: 15, fontWeight: '600', color: C.text },
  status: { fontSize: 14, fontWeight: '700' },
  sub: { color: C.sub, fontSize: 13 },
  note: { color: C.sub, fontSize: 12, lineHeight: 18 },
});
