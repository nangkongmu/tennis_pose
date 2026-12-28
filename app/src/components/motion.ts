/** 화면 움직임 도우미. 폰에서 '애니메이션 줄이기'를 켰으면 움직이지 않는다. */
import { useEffect, useState } from 'react';
import { AccessibilityInfo } from 'react-native';

/** null = 아직 확인 중 */
export function useReduceMotion(): boolean | null {
  const [reduce, setReduce] = useState<boolean | null>(null);
  useEffect(() => {
    let alive = true;
    AccessibilityInfo.isReduceMotionEnabled()
      .then((v) => { if (alive) setReduce(v); })
      .catch(() => { if (alive) setReduce(false); });
    return () => { alive = false; };
  }, []);
  return reduce;
}

/** 0에서 target 까지 빠르게 올라가는 숫자 (총점용). */
export function useCountUp(target: number, ms = 900): number {
  const reduce = useReduceMotion();
  const [v, setV] = useState(0);
  useEffect(() => {
    if (reduce === null) return;
    if (reduce) {
      setV(target);
      return;
    }
    const start = Date.now();
    const id = setInterval(() => {
      const t = Math.min(1, (Date.now() - start) / ms);
      setV(Math.round(target * (1 - (1 - t) ** 3)));
      if (t >= 1) clearInterval(id);
    }, 33);
    return () => clearInterval(id);
  }, [target, ms, reduce]);
  return v;
}
