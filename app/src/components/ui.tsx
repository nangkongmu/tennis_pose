/** 여러 화면에서 같이 쓰는 작은 부품 (버튼, 카드, 화면 틀). 색과 글꼴은 theme.ts. */
import type { ReactNode } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { useAppStore } from '../store/useAppStore';
import { C, DISPLAY } from '../theme';
import Icon, { type IconName } from './Icon';

export { C, DISPLAY };

/** 화면 틀. hero 는 위쪽 색 띠 안에 이어서 그린다 (결과 화면의 총점 등). */
export function Page({ title, children, hero, tone = 'clay' }: {
  title: string;
  children: ReactNode;
  hero?: ReactNode;
  tone?: 'clay' | 'forest';
}) {
  const back = useAppStore((s) => s.back);
  const canBack = useAppStore((s) => s.stack.length > 1);
  const insets = useSafeAreaInsets();
  const color = tone === 'clay' ? C.clay : C.forest;
  return (
    <View style={styles.page}>
      <View style={[styles.header, { backgroundColor: color, paddingTop: insets.top + 8 }]}>
        {canBack ? (
          <Pressable onPress={back} hitSlop={8} style={styles.backBtn} accessibilityRole="button" accessibilityLabel="뒤로">
            <Icon name="back" color={C.white} size={26} width={3} />
          </Pressable>
        ) : null}
        <Text style={styles.title} accessibilityRole="header">{title}</Text>
      </View>
      <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ paddingBottom: insets.bottom + 28 }}>
        <View style={{ backgroundColor: color }}>
          {hero}
          <Baseline />
        </View>
        <View style={styles.body}>{children}</View>
      </ScrollView>
    </View>
  );
}

/** 코트 베이스라인: 흰 선과 가운데 표시. */
function Baseline() {
  return (
    <View style={styles.baseline}>
      <View style={styles.centerMark} />
      <View style={styles.baselineBar} />
    </View>
  );
}

/** primary: 빨간 흙색, ball: 공 노랑(짙은 배경 위), ghost: 테두리만, ghostDark: 짙은 배경 위 테두리 */
type Kind = 'primary' | 'ball' | 'ghost' | 'ghostDark';
const BTN: Record<Kind, { bg: string; fg: string; border: string }> = {
  primary: { bg: C.clay, fg: C.white, border: C.clay },
  ball: { bg: C.ball, fg: C.text, border: C.ball },
  ghost: { bg: 'transparent', fg: C.forest, border: C.forest },
  ghostDark: { bg: 'transparent', fg: C.white, border: C.white },
};

export function Button({ title, onPress, disabled, loading, kind = 'primary', icon }: {
  title: string;
  onPress: () => void;
  disabled?: boolean;
  loading?: boolean;
  kind?: Kind;
  icon?: IconName;
}) {
  const k = BTN[kind];
  return (
    <Pressable
      onPress={onPress}
      disabled={disabled || loading}
      accessibilityRole="button"
      style={({ pressed }) => [
        styles.btn,
        { backgroundColor: k.bg, borderColor: k.border },
        (disabled || loading) && styles.btnDisabled,
        pressed && styles.pressed,
      ]}
    >
      {loading ? (
        <ActivityIndicator color={k.fg} />
      ) : (
        <>
          {icon ? <Icon name={icon} color={k.fg} /> : null}
          <Text style={[styles.btnText, { color: k.fg }]}>{title}</Text>
        </>
      )}
    </Pressable>
  );
}

export function Card({ title, children }: { title?: string; children: ReactNode }) {
  return (
    <View style={styles.card}>
      {title ? <Heading>{title}</Heading> : null}
      {children}
    </View>
  );
}

export function Heading({ children }: { children: ReactNode }) {
  return <Text style={styles.heading} accessibilityRole="header">{children}</Text>;
}

export function ErrorText({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <View style={styles.error}>
      <Icon name="warn" color={C.danger} size={18} />
      <Text style={styles.errorText}>{message}</Text>
    </View>
  );
}

/** 여러 개 중 하나 고르기. scroll 이면 옆으로 밀어서 본다. */
export function Chips<T extends string>({ options, value, onChange, scroll = false, dark = false }: {
  options: [T, string][];
  value: T | null;
  onChange: (v: T) => void;
  scroll?: boolean;
  dark?: boolean;
}) {
  const items = options.map(([v, label]) => {
    const on = v === value;
    return (
      <Pressable key={v} onPress={() => onChange(v)} accessibilityRole="button" accessibilityState={{ selected: on }}
        style={[styles.chip, dark && styles.chipDark, on && (dark ? styles.chipDarkOn : styles.chipOn)]}>
        <Text style={[styles.chipText, dark && { color: C.white }, on && { color: dark ? C.text : C.white }]}>{label}</Text>
      </Pressable>
    );
  });
  if (!scroll) return <View style={styles.chips}>{items}</View>;
  return (
    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }}>
      {items}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  page: { flex: 1, backgroundColor: C.bg },
  header: { flexDirection: 'row', alignItems: 'center', paddingHorizontal: 16, paddingBottom: 10, gap: 8 },
  backBtn: { width: 44, height: 44, marginLeft: -10, alignItems: 'center', justifyContent: 'center' },
  title: { ...DISPLAY, fontSize: 28, lineHeight: 44, color: C.white },
  baseline: { alignItems: 'center', paddingTop: 6 },
  centerMark: { width: 5, height: 12, backgroundColor: C.white },
  baselineBar: { alignSelf: 'stretch', height: 5, backgroundColor: C.white },
  body: { padding: 16, paddingTop: 18, gap: 14 },
  btn: {
    flexDirection: 'row', gap: 9, borderRadius: 14, borderWidth: 2, minHeight: 54, paddingHorizontal: 18,
    alignItems: 'center', justifyContent: 'center',
  },
  btnDisabled: { opacity: 0.45 },
  pressed: { transform: [{ scale: 0.97 }] },
  btnText: { fontSize: 17, fontWeight: '700' },
  card: { backgroundColor: C.card, borderRadius: 18, padding: 18, gap: 12 },
  heading: { ...DISPLAY, fontSize: 22, lineHeight: 28, color: C.text },
  error: { flexDirection: 'row', gap: 8, alignItems: 'center', backgroundColor: C.dangerBg, borderRadius: 10, padding: 12 },
  errorText: { flex: 1, color: C.danger, fontSize: 14, lineHeight: 20 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  chip: { minHeight: 42, justifyContent: 'center', borderRadius: 21, paddingHorizontal: 17, backgroundColor: C.bg },
  chipOn: { backgroundColor: C.forest },
  chipDark: { backgroundColor: C.forestLight },
  chipDarkOn: { backgroundColor: C.ball },
  chipText: { fontSize: 15, fontWeight: '600', color: C.sub },
});
