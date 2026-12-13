/** 앱 전체 상태 (Zustand): 로그인 토큰, 서버 주소, 지금 보고 있는 화면. */
import * as SecureStore from 'expo-secure-store';
import { create } from 'zustand';

import { Api, DEFAULT_SERVER_URL } from '../api/client';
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
  serverUrl: string;
  token: string | null;
  user: UserOut | null;
  stack: Screen[];
  api: () => Api;
  init: () => Promise<void>;
  setServerUrl: (url: string) => Promise<void>;
  setSession: (token: string, user: UserOut) => Promise<void>;
  logout: () => Promise<void>;
  go: (s: Screen) => void;
  replace: (s: Screen) => void;
  back: () => boolean;
};

export const useAppStore = create<State>((set, get) => ({
  ready: false,
  serverUrl: DEFAULT_SERVER_URL,
  token: null,
  user: null,
  stack: [{ name: 'login' }],

  api: () => new Api(get().serverUrl, get().token),

  init: async () => {
    const [token, serverUrl] = await Promise.all([
      SecureStore.getItemAsync(TOKEN_KEY),
      SecureStore.getItemAsync(SERVER_KEY),
    ]);
    const url = serverUrl || DEFAULT_SERVER_URL;
    set({ serverUrl: url });
    if (token) {
      try {
        const user = await new Api(url, token).me();
        set({ token, user, stack: [{ name: 'home' }] });
      } catch {
        // 토큰 만료 또는 서버 꺼짐 → 로그인 화면
      }
    }
    set({ ready: true });
  },

  setServerUrl: async (url) => {
    const clean = url.trim().replace(/\/+$/, '') || DEFAULT_SERVER_URL;
    set({ serverUrl: clean });
    await SecureStore.setItemAsync(SERVER_KEY, clean);
  },

  setSession: async (token, user) => {
    await SecureStore.setItemAsync(TOKEN_KEY, token);
    set({ token, user, stack: [{ name: 'home' }] });
  },

  logout: async () => {
    await SecureStore.deleteItemAsync(TOKEN_KEY);
    set({ token: null, user: null, stack: [{ name: 'login' }] });
  },

  go: (s) => set({ stack: [...get().stack, s] }),
  replace: (s) => set({ stack: [...get().stack.slice(0, -1), s] }),
  back: () => {
    const { stack } = get();
    if (stack.length <= 1) return false;
    set({ stack: stack.slice(0, -1) });
    return true;
  },
}));
