/** 관절별 세부 분석: 구간(백스윙·임팩트·팔로스루)을 고르면 관절 12곳의 각도를 기준과 비교해 보여준다. */
import { useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import type { JointOut, JointPhase } from '../api/types';
import { JOINT_PHASES, jointStatus, jointValueText } from '../utils/joints';
import { C, Card, Chips } from './ui';

export default function JointDetail({ joints, provisional, selected, onSelect }: {
  joints: JointOut[];
  provisional: boolean;
  selected: string | null;
  onSelect: (code: string | null) => void;
}) {
  const [phase, setPhase] = useState<JointPhase>('impact');
  return (
    <Card title="관절별 자세히 보기">
      <Chips options={JOINT_PHASES.map((p): [JointPhase, string] => [p.code, p.label])} value={phase} onChange={setPhase} />
      <View>
      {joints.map((j) => {
        const cell = j.phases[phase];
        const s = jointStatus(cell);
        const on = selected === j.code;
        return (
          <Pressable key={j.code} onPress={() => onSelect(on ? null : j.code)} style={[styles.row, on && styles.rowOn]}>
            <View style={{ flex: 1 }}>
              <Text style={styles.name}>{j.name}</Text>
              <Text style={styles.sub}>{jointValueText(cell)}</Text>
            </View>
            <View style={[styles.dot, { backgroundColor: s.color }]} />
            <Text style={[styles.status, { color: s.color }]}>{s.label}</Text>
          </Pressable>
        );
      })}
      </View>
      <Text style={styles.note}>
        총점에는 들어가지 않아요. 관절을 누르면 위 모범 동작에서 빨갛게 보여요.
        {provisional ? '\n정면 영상으로 만든 임시 기준이라, 옆에서 찍은 영상은 다르게 나올 수 있어요.'
          : '\n알카라스 스윙 몇 개로 만든 기준이라 아직 넉넉하지 않아요. 참고로 봐 주세요.'}
      </Text>
    </Card>
  );
}

const styles = StyleSheet.create({
  row: {
    flexDirection: 'row', alignItems: 'center', gap: 7, minHeight: 60, paddingVertical: 9, paddingHorizontal: 10,
    marginHorizontal: -10, borderBottomWidth: 1, borderBottomColor: C.line,
  },
  rowOn: { backgroundColor: C.dangerBg, borderRadius: 10, borderBottomColor: 'transparent' },
  name: { fontSize: 16, fontWeight: '600', color: C.text },
  dot: { width: 9, height: 9, borderRadius: 5 },
  status: { fontSize: 14, fontWeight: '700' },
  sub: { color: C.sub, fontSize: 13 },
  note: { color: C.sub, fontSize: 13, lineHeight: 19 },
});
