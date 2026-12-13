import { errorMessage, joinUrl } from '../api/client';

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
});
