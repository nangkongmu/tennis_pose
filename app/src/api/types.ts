/** 서버(server/app/schemas) 응답 모양. 서버를 바꾸면 여기도 같이 바꾼다. */

export type Level = 'beginner' | 'intermediate' | 'advanced';
export type AnalysisStatus = 'queued' | 'processing' | 'done' | 'failed';

export type TokenOut = { access_token: string; token_type: string };

export type UserOut = {
  id: number;
  email: string;
  nickname: string | null;
  dominant_hand: 'right' | 'left';
  skill_level: Level | null;
  height_cm: number | null;
  data_consent: boolean;
  created_at: string;
};

export type SignupIn = {
  email: string;
  password: string;
  nickname?: string;
  dominant_hand?: 'right' | 'left';
  skill_level?: Level;
};

export type UploadUrlOut = {
  upload_url: string;
  storage_path: string;
  method: string;
  headers: Record<string, string>;
  expires_in: number;
};

export type VideoOut = {
  id: number;
  source: string;
  stroke_type: string;
  storage_path: string;
  analysis_id: number | null;
  created_at: string;
};

export type MetricOut = {
  code: string;
  phase: string;
  value: number | null;
  reference: number[];
  score: number | null;
};

/** 관절별 세부 분석 (details.joints, analysis/joints.py). 총점에는 들어가지 않는다. */
export type JointPhase = 'backswing' | 'impact' | 'follow_through';
export type JointCell = {
  value: number | null; // 각도(°). 잘 안 보였으면 null
  min: number | null;
  max: number | null;
  status: 'ok' | 'slight' | 'big' | 'unknown';
  direction: 'low' | 'high' | null;
};
export type JointOut = { code: string; name: string; phases: Record<JointPhase, JointCell> };

export type FeedbackOut = {
  priority: number;
  metric: string;
  message: string;
  source: string;
  highlight_joint: string | null;
};

export type AnalysisOut = {
  id: number;
  video_id: number;
  status: AnalysisStatus;
  total_score: number | null;
  impact_frame: number | null;
  result_video_url: string | null;
  keypoints_url: string | null;
  target_level: Level | 'pro' | null;
  estimated_level: Level | null;
  standards_version: string | null;
  provisional: boolean | null;
  error_message: string | null;
  created_at: string | null;
  finished_at: string | null;
  metrics: MetricOut[];
  feedbacks: FeedbackOut[];
  details: Record<string, unknown> | null;
};

export type AnalysisListItem = {
  id: number;
  video_id: number;
  status: AnalysisStatus;
  total_score: number | null;
  stroke_type: string;
  created_at: string;
};

export type AnalysisPage = { page: number; size: number; total: number; items: AnalysisListItem[] };

export type ReferenceOut = {
  id: number;
  name: string;
  stroke_type: string;
  dominant_hand: string;
  metric_ranges: Record<string, number[]> | null;
  is_active: boolean;
};

/** 모범 동작: 정규화된 관절 좌표 (프레임 × 33관절 × [x, y]), 엉덩이 중심, y는 아래가 +. */
export type ReferenceMotion = {
  pose: number[][][];
  curves: Record<string, number[]>;
  impact_pos: number;
  backswing_end_pos: number;
  provisional?: boolean;
  duration_sec?: number | null; // 실제 스윙 시간. 있으면 1배속 = 실제 속도
  back?: ReferenceMotion | null; // 뒤에서 본 모습 (보기 전용, 채점은 측면 기준)
};

export type ReferenceDetail = ReferenceOut & { motion: ReferenceMotion | null };

/** 촬영 조건 검사 결과 (POST /setup-check, analysis/setup_checker.py). */
export type SetupCheckCode = 'full_body' | 'side_view' | 'distance';
export type SetupCheckItem = { code: string; ok: boolean; value: number | null; message: string };
export type SetupCheckOut = {
  person: boolean;
  ok: boolean;
  checks: SetupCheckItem[];
  image_size: [number, number];
  /** 33개 관절 [x(0~1), y(0~1), 신뢰도]. 사람이 없으면 null */
  landmarks: [number, number, number][] | null;
};

/** 지표별 점수 추이 (GET /analyses/stats). 오래된 것부터. */
export type StatPoint = { analysis_id: number; date: string; value: number | null; score: number | null };
export type StatsOut = { total_score: StatPoint[]; metrics: Record<string, StatPoint[]> };
