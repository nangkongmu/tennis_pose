/** 서버에서 기준 스윙(모범 동작)을 한 번 받아와 기억해 둔다. */
import { useEffect, useState } from 'react';

import type { ReferenceDetail } from '../api/types';
import { useAppStore } from '../store/useAppStore';

let cache: ReferenceDetail | null = null;

export function useReferenceMotion() {
  const api = useAppStore((s) => s.api);
  const [ref, setRef] = useState<ReferenceDetail | null>(cache);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (cache) return;
    let alive = true;
    (async () => {
      try {
        const list = await api().listReferences();
        const active = list.find((r) => r.is_active) ?? list[0];
        if (!active) throw new Error('서버에 기준 스윙이 없어요');
        const detail = await api().getReference(active.id);
        if (!detail.motion) throw new Error('기준 스윙에 동작 데이터가 없어요');
        cache = detail;
        if (alive) setRef(detail);
      } catch (e) {
        if (alive) setError(e instanceof Error ? e.message : String(e));
      }
    })();
    return () => {
      alive = false;
    };
  }, [api]);

  return { ref, error };
}
