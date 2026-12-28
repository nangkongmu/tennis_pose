/** 앱 전체 색과 글꼴. 클레이 코트(빨간 흙), 코트 뒤 초록 막, 테니스공 노랑에서 가져왔다. */
export const C = {
  bg: '#ECEFE8',
  card: '#FFFFFF',
  text: '#14231C',
  sub: '#56645C',
  line: '#D5DBD2',
  clay: '#C8461F',
  clayDark: '#9E3213',
  forest: '#0F3D2E',
  forestDark: '#0A2C21',
  forestLight: '#1D5642',
  ball: '#DDF247',
  ballShade: '#B4CB25',
  white: '#FFFFFF',
  onDarkSub: '#C4D6CB', // 짙은 초록 위의 보조 글자
  danger: '#C4122F',
  dangerBg: '#FCE6E8',
  mark: '#FF5140', // 초록 코트 위에서 강조하는 관절
  ok: '#1E8E3E',
};

/** 제목·숫자용 글꼴. 글꼴 자체가 굵어서 fontWeight 를 같이 쓰면 안드로이드에서 번져 보인다. */
export const DISPLAY = { fontFamily: 'BlackHanSans', fontWeight: 'normal' } as const;
