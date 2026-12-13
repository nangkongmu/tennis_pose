/** 모범 동작만 따로 보는 화면. */
import { ActivityIndicator, StyleSheet, Text } from 'react-native';

import { useReferenceMotion } from '../avatar/useReferenceMotion';
import DemoPlayer from '../components/DemoPlayer';
import { C, Card, ErrorText, Page } from '../components/ui';
import { useAppStore } from '../store/useAppStore';

export default function DemoScreen({ highlight }: { highlight?: string | null }) {
  const hand = useAppStore((s) => s.user?.dominant_hand ?? 'right');
  const { ref, error } = useReferenceMotion();
  return (
    <Page title="모범 동작">
      <Card>
        <Text style={styles.sub}>{ref ? ref.name : ''} · 측면에서 본 포핸드</Text>
        <ErrorText message={error} />
        {ref?.motion ? <DemoPlayer motion={ref.motion} highlight={highlight} hand={hand} /> : null}
        {!ref && !error ? <ActivityIndicator color={C.primary} /> : null}
        {ref?.motion?.provisional ? <Text style={styles.sub}>※ 지금은 임시 기준 스윙이에요 (나중에 프로·코치 영상으로 교체)</Text> : null}
      </Card>
    </Page>
  );
}

const styles = StyleSheet.create({
  sub: { color: C.sub, fontSize: 13, textAlign: 'center' },
});
