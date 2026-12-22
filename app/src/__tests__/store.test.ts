import * as SecureStore from 'expo-secure-store';

import { currentScreen, useAppStore } from '../store/useAppStore';

jest.mock('expo-secure-store', () => ({
  getItemAsync: jest.fn(async () => null),
  setItemAsync: jest.fn(async () => undefined),
  deleteItemAsync: jest.fn(async () => undefined),
}));

const get = () => useAppStore.getState();
const savedToken = () =>
  (SecureStore.getItemAsync as jest.Mock).mockImplementation(async (k: string) => (k === 'token' ? 'old' : null));
const reply = (status: number, body: unknown) =>
  (globalThis.fetch = jest.fn(async () => ({ ok: status < 400, status, text: async () => JSON.stringify(body) })) as never);

beforeEach(() => {
  (SecureStore.getItemAsync as jest.Mock).mockImplementation(async () => null);
  useAppStore.setState({ token: null, user: null, notice: null, canReconnect: false, stack: [{ name: 'home' }] });
});

describe('화면 바꾸기', () => {
  it('업로드 화면에 그대로 있으면 결과 화면으로 바꾼다', () => {
    get().go({ name: 'upload' });
    expect(get().replaceFrom(currentScreen(), { name: 'result', analysisId: 1 })).toBe(true);
    expect(get().stack.map((s) => s.name)).toEqual(['home', 'result']);
  });
  it('올리는 중에 나갔으면 홈 화면을 덮어쓰지 않는다', () => {
    get().go({ name: 'upload' });
    const me = currentScreen();
    get().back();
    expect(get().replaceFrom(me, { name: 'result', analysisId: 1 })).toBe(false);
    expect(get().stack).toEqual([{ name: 'home' }]);
  });
  it('나갔다가 같은 화면을 새로 열었어도 새 화면은 건드리지 않는다', () => {
    get().go({ name: 'camera' });
    const me = currentScreen();
    get().back();
    get().go({ name: 'camera' });
    expect(get().replaceFrom(me, { name: 'result', analysisId: 1 })).toBe(false);
  });
});

describe('로그인 상태', () => {
  it('쓰는 도중 로그인이 만료되면 로그인 화면으로 보내고 이유를 알려준다', async () => {
    useAppStore.setState({ token: 'old' });
    reply(401, { detail: '로그인이 필요해요' });
    await expect(get().api().stats()).rejects.toThrow();
    expect(get().token).toBeNull();
    expect(get().stack).toEqual([{ name: 'login' }]);
    expect(get().notice).toContain('다시 로그인');
  });
  it('앱을 켤 때 서버가 꺼져 있으면 다시 연결할 수 있다', async () => {
    savedToken();
    useAppStore.setState({ stack: [{ name: 'login' }] });
    globalThis.fetch = jest.fn(async () => { throw new Error('down'); }) as never;
    await get().init();
    expect(get().ready).toBe(true);
    expect(get().canReconnect).toBe(true);
    expect(get().notice).toContain('연결할 수 없어요');

    reply(200, { id: 1, email: 'a@test.com' });
    await get().init();
    expect(get().stack).toEqual([{ name: 'home' }]);
    expect(get().canReconnect).toBe(false);
  });
  it('저장된 값을 못 읽어도 로딩 화면에 멈추지 않는다', async () => {
    (SecureStore.getItemAsync as jest.Mock).mockRejectedValue(new Error('keystore'));
    await get().init();
    expect(get().ready).toBe(true);
  });
});
