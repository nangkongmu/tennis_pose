/** 앱 전체 상태 (Zustand): 로그인 토큰, 서버 주소, 지금 보고 있는 화면. */
import * as SecureStore from 'expo-secure-store';
import { create } from 'zustand';

import { Api, ApiError, DEFAULT_SERVER_URL, normalizeServerUrl } from '../api/client';
import type { UserOut } from '../api/types';

export type Screen =
  | { name: 'login' }
  | { name: 'home' }
  | { name: 'upload' }
  | { name: 'camera' }
  | { name: 'result'; analysisId: number }
  | { name: 'history' }
  | { name: 'compare'; beforeId: number; afterId: number }
  | { name: 'demo'; highlight?: string | null };

const TOKEN_KEY = 'token';
const SERVER_KEY = 'serverUrl';

type State = {
  ready: boolean;
  /** 로그인 화면에 띄울 안내 (서버 꺼짐, 로그인 만료) */
  notice: string | null;
  /** 저장된 로그인은 있는데 서버에 못 붙었다 → '다시 연결' 버튼을 보여준다 */
  canReconnect: boolean;
  serverUrl: string;
  token: string | null;
  user: UserOut | null;
  stack: Screen[];
  api: () => Api;
  init: () => Promise<void>;
  setServerUrl: (url: string) => Promise<void>;
  setUser: (user: UserOut) => void;
  setSession: (token: string, user: UserOut) => Promise<void>;
  logout: () => Promise<void>;
  go: (s: Screen) => void;
  replace: (s: Screen) => void;
  /** from 이 아직 맨 위 화면일 때만 to 로 바꾼다. 기다리는 사이 사용자가 나갔으면 그대로 둔다. */
  replaceFrom: (from: Screen, to: Screen) => boolean;
  back: () => boolean;
};

export const useAppStore = create<State>((set, get) => ({
  ready: false,
  notice: null,
  canReconnect: false,
  serverUrl: DEFAULT_SERVER_URL,
  token: null,
  user: null,
  stack: [{ name: 'login' }],

  api: () => {
    const token = get().token;
    return new Api(get().serverUrl, token, () => {
      if (get().token !== token) return; // 이미 로그아웃했거나 다시 로그인함
      void get().logout();
      set({ notice: '로그인한 지 오래됐어요. 다시 로그인해 주세요' });
    });
  },

  init: async () => {
    set({ ready: false, notice: null, canReconnect: false });
    let token: string | null = null;
    let serverUrl: string | null = null;
    try {
      [token, serverUrl] = await Promise.all([
        SecureStore.getItemAsync(TOKEN_KEY),
        SecureStore.getItemAsync(SERVER_KEY),
      ]);
    } catch {
      // 저장된 값을 못 읽으면 (앱 재설치 등) 처음 켠 것처럼 시작한다
    }
    const url = serverUrl || DEFAULT_SERVER_URL;
    set({ serverUrl: url });
    if (token) {
      try {
        const user = await new Api(url, token).me();
        set({ token, user, stack: [{ name: 'home' }] });
      } catch (e) {
        const expired = e instanceof ApiError && e.status === 401;
        set({
          notice: expired ? '로그인한 지 오래됐어요. 다시 로그인해 주세요' : (e as Error).message,
          canReconnect: !expired,
        });
      }
    }
    set({ ready: true });
  },

  setServerUrl: async (url) => {
    const clean = normalizeServerUrl(url);
    set({ serverUrl: clean });
    await SecureStore.setItemAsync(SERVER_KEY, clean);
  },

  setUser: (user) => set({ user }),

  setSession: async (token, user) => {
    await SecureStore.setItemAsync(TOKEN_KEY, token);
    set({ token, user, notice: null, canReconnect: false, stack: [{ name: 'home' }] });
  },

  logout: async () => {
    set({ token: null, user: null, notice: null, stack: [{ name: 'login' }] });
    await SecureStore.deleteItemAsync(TOKEN_KEY);
  },

  go: (s) => set({ stack: [...get().stack, s] }),
  replace: (s) => set({ stack: [...get().stack.slice(0, -1), s] }),
  replaceFrom: (from, to) => {
    const { stack, replace } = get();
    if (stack[stack.length - 1] !== from) return false;
    replace(to);
    return true;
  },
  back: () => {
    const { stack } = get();
    if (stack.length <= 1) return false;
    set({ stack: stack.slice(0, -1) });
    return true;
  },
}));

/** 이 화면이 열릴 때의 화면 항목. replaceFrom 에 넘겨 '아직 이 화면인지' 확인하는 데 쓴다. */
export function currentScreen(): Screen {
  const { stack } = useAppStore.getState();
  return stack[stack.length - 1];
}
