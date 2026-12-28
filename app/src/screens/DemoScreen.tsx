/** 모범 동작만 따로 보는 화면. */
import { StyleSheet, Text, View } from 'react-native';

import { useReferenceMotion } from '../avatar/useReferenceMotion';
import { BouncingBall } from '../components/art';
import DemoPlayer from '../components/DemoPlayer';
import { C, ErrorText, Page } from '../components/ui';
import { useAppStore } from '../store/useAppStore';

export default function DemoScreen({ highlight }: { highlight?: string | null }) {
  const hand = useAppStore((s) => s.user?.dominant_hand ?? 'right');
  const { ref, error } = useReferenceMotion();
  return (
    <Page title="모범 동작" tone="forest" hero={(
      <View style={styles.hero}>
        {ref ? <Text style={styles.name}>{ref.name}</Text> : null}
        {ref?.motion ? <DemoPlayer motion={ref.motion} highlight={highlight} hand={hand} /> : null}
        {!ref && !error ? <BouncingBall size={44} shadow={C.forestDark} /> : null}
      </View>
    )}>
      <ErrorText message={error} />
      {ref?.motion?.provisional ? <Text style={styles.sub}>지금은 임시 기준 스윙이에요 (나중에 프로·코치 영상으로 교체)</Text> : null}
    </Page>
  );
}

const styles = StyleSheet.create({
  hero: { paddingHorizontal: 16, paddingBottom: 12, gap: 10 },
  name: { color: C.onDarkSub, fontSize: 15 },
  sub: { color: C.sub, fontSize: 13, textAlign: 'center' },
});
