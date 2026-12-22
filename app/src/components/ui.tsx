/** 여러 화면에서 같이 쓰는 작은 부품 (버튼, 화면 틀). */
import type { ReactNode } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { useAppStore } from '../store/useAppStore';

export const C = {
  bg: '#F6F7F9',
  card: '#FFFFFF',
  text: '#202124',
  sub: '#5F6368',
  primary: '#1A73E8',
  line: '#E0E3E7',
  danger: '#D93025',
};

export function Page({ title, children, scroll = true, showBack = true }: {
  title: string;
  children: ReactNode;
  scroll?: boolean;
  showBack?: boolean;
}) {
  const back = useAppStore((s) => s.back);
  const canBack = useAppStore((s) => s.stack.length > 1);
  return (
    <SafeAreaView style={styles.safe} edges={['top', 'bottom']}>
      <View style={styles.header}>
        {showBack && canBack ? (
          <Pressable onPress={back} hitSlop={12} style={styles.backBtn}>
            <Text style={styles.backText}>‹ 뒤로</Text>
          </Pressable>
        ) : null}
        <Text style={styles.title}>{title}</Text>
      </View>
      {scroll ? (
        <ScrollView contentContainerStyle={styles.body}>{children}</ScrollView>
      ) : (
        <View style={[styles.body, { flex: 1 }]}>{children}</View>
      )}
    </SafeAreaView>
  );
}

export function Button({ title, onPress, disabled, loading, kind = 'primary' }: {
  title: string;
  onPress: () => void;
  disabled?: boolean;
  loading?: boolean;
  kind?: 'primary' | 'ghost';
}) {
  const ghost = kind === 'ghost';
  return (
    <Pressable
      onPress={onPress}
      disabled={disabled || loading}
      style={({ pressed }) => [
        styles.btn,
        ghost ? styles.btnGhost : null,
        (disabled || loading) && styles.btnDisabled,
        pressed && { opacity: 0.8 },
      ]}
    >
      {loading ? (
        <ActivityIndicator color={ghost ? C.primary : '#fff'} />
      ) : (
        <Text style={[styles.btnText, ghost && { color: C.primary }]}>{title}</Text>
      )}
    </Pressable>
  );
}

export function Card({ children }: { children: ReactNode }) {
  return <View style={styles.card}>{children}</View>;
}

export function ErrorText({ message }: { message: string | null }) {
  return message ? <Text style={styles.error}>{message}</Text> : null;
}

/** 여러 개 중 하나 고르기. */
export function Chips<T extends string>({ options, value, onChange }: {
  options: [T, string][];
  value: T | null;
  onChange: (v: T) => void;
}) {
  return (
    <View style={styles.chips}>
      {options.map(([v, label]) => (
        <Pressable key={v} onPress={() => onChange(v)} style={[styles.chip, v === value && styles.chipOn]}>
          <Text style={[styles.chipText, v === value && { color: '#fff' }]}>{label}</Text>
        </Pressable>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: C.bg },
  header: { flexDirection: 'row', alignItems: 'center', paddingHorizontal: 16, paddingVertical: 12, gap: 12 },
  backBtn: { paddingVertical: 4 },
  backText: { fontSize: 17, color: C.primary },
  title: { fontSize: 20, fontWeight: '700', color: C.text },
  body: { padding: 16, gap: 12 },
  btn: { backgroundColor: C.primary, borderRadius: 10, paddingVertical: 14, alignItems: 'center' },
  btnGhost: { backgroundColor: 'transparent', borderWidth: 1, borderColor: C.primary },
  btnDisabled: { opacity: 0.5 },
  btnText: { color: '#fff', fontSize: 16, fontWeight: '600' },
  card: { backgroundColor: C.card, borderRadius: 12, padding: 16, gap: 8, borderWidth: 1, borderColor: C.line },
  error: { color: C.danger, fontSize: 14 },
  chips: { flexDirection: 'row', gap: 8 },
  chip: { borderWidth: 1, borderColor: C.primary, borderRadius: 16, paddingHorizontal: 14, paddingVertical: 6 },
  chipOn: { backgroundColor: C.primary },
  chipText: { color: C.primary },
});
