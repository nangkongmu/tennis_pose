/**
 * 서버 통신. 서버 주소 기본값은 http://localhost:8000
 * (폰을 USB로 연결하고 `adb reverse tcp:8000 tcp:8000` 하면 폰의 localhost 가 PC 로 이어진다)
 */
import { File } from 'expo-file-system';

import type {
  AnalysisOut,
  AnalysisPage,
  ReferenceDetail,
  ReferenceOut,
  SetupCheckOut,
  SignupIn,
  StatsOut,
  TokenOut,
  UploadUrlOut,
  UserOut,
  VideoOut,
} from './types';

export const DEFAULT_SERVER_URL = process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000';

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

/** FastAPI 오류 응답(detail)을 사람이 읽을 문장으로. */
export function errorMessage(status: number, body: unknown): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0] as { loc?: unknown[]; msg?: string };
    const field = first.loc?.[first.loc.length - 1];
    if (field === 'email') return '이메일 형식을 확인해 주세요';
    if (field === 'password') return '비밀번호는 8자 이상이어야 해요';
    return first.msg ?? '입력값을 확인해 주세요';
  }
  if (status === 401) return '다시 로그인해 주세요';
  return `서버 오류 (${status})`;
}

export function joinUrl(base: string, path: string): string {
  return base.replace(/\/+$/, '') + '/' + path.replace(/^\/+/, '');
}

type Options = { method?: string; body?: unknown; token?: string | null };

export class Api {
  constructor(public baseUrl: string, public token: string | null = null) {}

  async request<T>(path: string, { method = 'GET', body }: Options = {}): Promise<T> {
    const headers: Record<string, string> = { Accept: 'application/json' };
    if (body !== undefined) headers['Content-Type'] = 'application/json';
    if (this.token) headers.Authorization = `Bearer ${this.token}`;
    let res: Response;
    try {
      res = await fetch(joinUrl(this.baseUrl, `/api/v1${path}`), {
        method,
        headers,
        body: body === undefined ? undefined : JSON.stringify(body),
      });
    } catch {
      throw new ApiError(0, `서버(${this.baseUrl})에 연결할 수 없어요. 서버가 켜져 있는지, adb reverse 를 했는지 확인해 주세요`);
    }
    const text = await res.text();
    let data: unknown = null;
    try {
      data = text ? JSON.parse(text) : null;
    } catch {
      data = null;
    }
    if (!res.ok) throw new ApiError(res.status, errorMessage(res.status, data));
    return data as T;
  }

  login(email: string, password: string) {
    return this.request<TokenOut>('/auth/login', { method: 'POST', body: { email, password } });
  }
  signup(body: SignupIn) {
    return this.request<UserOut>('/auth/signup', { method: 'POST', body });
  }
  me() {
    return this.request<UserOut>('/users/me');
  }
  getAnalysis(id: number) {
    return this.request<AnalysisOut>(`/analyses/${id}`);
  }
  listAnalyses(page = 1) {
    return this.request<AnalysisPage>(`/analyses?page=${page}&size=50`);
  }
  stats() {
    return this.request<StatsOut>('/analyses/stats');
  }
  listReferences() {
    return this.request<ReferenceOut[]>('/references');
  }
  getReference(id: number) {
    return this.request<ReferenceDetail>(`/references/${id}`);
  }

  /** 촬영 조건 검사: 카메라 사진 한 장을 보내면 전신·측면·거리 판정을 받는다. */
  async setupCheck(imageUri: string): Promise<SetupCheckOut> {
    const form = new FormData();
    // React Native 의 FormData 는 {uri, name, type} 으로 파일을 붙인다
    form.append('image', { uri: imageUri, name: 'frame.jpg', type: 'image/jpeg' } as unknown as Blob);
    const headers: Record<string, string> = { Accept: 'application/json' };
    if (this.token) headers.Authorization = `Bearer ${this.token}`;
    let res: Response;
    try {
      res = await fetch(joinUrl(this.baseUrl, '/api/v1/setup-check'), { method: 'POST', headers, body: form });
    } catch {
      throw new ApiError(0, `서버(${this.baseUrl})에 연결할 수 없어요`);
    }
    const data = await res.json().catch(() => null);
    if (!res.ok) throw new ApiError(res.status, errorMessage(res.status, data));
    return data as SetupCheckOut;
  }

  /**
   * 영상 올리고 분석 요청 (기획서 8장 흐름).
   * upload-url → 저장소로 PUT → 영상 등록 → 분석 요청. 반환값은 분석 결과(처음엔 queued).
   */
  async uploadAndAnalyze(
    fileUri: string,
    fileName: string,
    onStep: (step: string, progress?: number) => void,
    extra: { source?: 'camera' | 'upload'; setupCheck?: Record<string, unknown> | null } = {},
  ): Promise<AnalysisOut> {
    const ext = (fileName.split('.').pop() ?? 'mp4').toLowerCase();
    const contentType = ext === 'mov' ? 'video/quicktime' : 'video/mp4';
    onStep('업로드 주소 받는 중');
    const up = await this.request<UploadUrlOut>('/videos/upload-url', {
      method: 'POST',
      body: { filename: `swing.${ext}`, content_type: contentType },
    });

    onStep('영상 올리는 중', 0);
    let result;
    try {
      result = await new File(fileUri).upload(up.upload_url, {
        httpMethod: 'PUT',
        headers: up.headers,
        onProgress: ({ bytesSent, totalBytes }) =>
          onStep('영상 올리는 중', totalBytes > 0 ? bytesSent / totalBytes : undefined),
      });
    } catch {
      throw new ApiError(0, '영상 저장소(포트 9000)에 연결할 수 없어요. `adb reverse tcp:9000 tcp:9000` 을 했는지 확인해 주세요');
    }
    if (result.status < 200 || result.status >= 300) {
      throw new ApiError(result.status, `영상 올리기 실패 (${result.status})`);
    }

    onStep('영상 등록 중');
    const video = await this.request<VideoOut>('/videos', {
      method: 'POST',
      body: {
        storage_path: up.storage_path,
        source: extra.source ?? 'upload',
        stroke_type: 'forehand',
        setup_check: extra.setupCheck ?? null,
      },
    });
    onStep('분석 요청 중');
    return this.request<AnalysisOut>(`/videos/${video.id}/analyses`, { method: 'POST' });
  }
}
