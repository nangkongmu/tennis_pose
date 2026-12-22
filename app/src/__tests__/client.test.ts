import { Api, errorMessage, joinUrl, normalizeServerUrl, videoExt } from '../api/client';

describe('client', () => {
  it('joinUrl 은 슬래시를 하나로', () => {
    expect(joinUrl('http://localhost:8000/', '/api/v1/x')).toBe('http://localhost:8000/api/v1/x');
    expect(joinUrl('http://a', 'b')).toBe('http://a/b');
  });
  it('FastAPI 오류 문장 꺼내기', () => {
    expect(errorMessage(401, { detail: '이메일 또는 비밀번호가 틀렸어요' })).toBe('이메일 또는 비밀번호가 틀렸어요');
    expect(errorMessage(422, { detail: [{ loc: ['body', 'password'], msg: 'too short' }] })).toBe('비밀번호는 8자 이상이어야 해요');
    expect(errorMessage(422, { detail: [{ loc: ['body', 'nickname'], msg: 'too long' }] })).toBe('too long');
    expect(errorMessage(401, null)).toBe('다시 로그인해 주세요');
    expect(errorMessage(500, null)).toBe('서버 오류 (500)');
  });
  it('비밀번호가 너무 길 때', () => {
    expect(errorMessage(422, { detail: [{ type: 'value_error', loc: ['body', 'password'], msg: 'x' }] })).toBe('비밀번호가 너무 길어요');
  });
  it('서버 주소에 http:// 를 빼먹어도 된다', () => {
    expect(normalizeServerUrl(' 192.168.0.10:8000/ ')).toBe('http://192.168.0.10:8000');
    expect(normalizeServerUrl('https://a.com')).toBe('https://a.com');
  });
  it('확장자 없는 파일 이름은 mp4 로', () => {
    expect(videoExt('swing.MOV')).toBe('mov');
    expect(videoExt('1000001234')).toBe('mp4');
    expect(videoExt('')).toBe('mp4');
  });
  it('서버가 답이 없으면 15초 뒤 포기한다', async () => {
    jest.useFakeTimers();
    globalThis.fetch = jest.fn((_url, init) => new Promise((_ok, fail) => {
      init.signal.addEventListener('abort', () => fail(new Error('aborted')));
    })) as never;
    const waiting = expect(new Api('http://10.0.0.1:8000').me()).rejects.toThrow('연결할 수 없어요');
    jest.advanceTimersByTime(15000);
    await waiting;
    jest.useRealTimers();
  });
});
