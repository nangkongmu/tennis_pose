/** 선으로 그린 아이콘 모음 (24×24). 이모지는 폰마다 모양이 달라서 쓰지 않는다. */
import Svg, { Path } from 'react-native-svg';

const PATHS = {
  back: 'M15 5l-7 7 7 7',
  next: 'M9 5l7 7-7 7',
  down: 'M5 9l7 7 7-7',
  up: 'M5 15l7-7 7 7',
  camera: 'M3 8.5h4l1.8-3h6.4l1.8 3h4V19H3zM12 10a3.4 3.4 0 1 0 0 6.8a3.4 3.4 0 1 0 0-6.8',
  film: 'M4 5h16v14H4zM10 9l5 3-5 3z',
  check: 'M5 12.5l4.5 4.5L19 7.5',
  close: 'M6 6l12 12M18 6L6 18',
  play: 'M7 5l12 7-12 7z',
  pause: 'M8 5v14M16 5v14',
  warn: 'M12 4l9 16H3zM12 10v4.5M12 17v.4',
  box: 'M5 5h14v14H5z',
  boxOn: 'M5 5h14v14H5zM8.5 12l2.5 2.5 4.5-5',
} as const;

export type IconName = keyof typeof PATHS;

export default function Icon({ name, size = 22, color, width = 2.4 }: {
  name: IconName;
  size?: number;
  color: string;
  width?: number;
}) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24">
      <Path d={PATHS[name]} stroke={color} strokeWidth={width} fill="none" strokeLinecap="round" strokeLinejoin="round" />
    </Svg>
  );
}
