import type {
  Approval,
  CreateBriefResponse,
  BriefIn,
  Script,
  Segment,
  SegmentDiff,
} from "./types";

export class ApiError extends Error {
  status: number;
  detail: unknown;
  constructor(status: number, detail: unknown) {
    super(typeof detail === "string" ? detail : `HTTP ${status}`);
    this.status = status;
    this.detail = detail;
  }
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const text = await res.text();
  const data = text ? JSON.parse(text) : null;
  if (!res.ok) {
    const detail = data && typeof data === "object" && "detail" in data ? data.detail : data;
    throw new ApiError(res.status, detail);
  }
  return data as T;
}

export interface GenerateBody {
  directives?: Record<string, unknown>[];
  acknowledge?: boolean;
}

export const api = {
  createBrief: (brief: BriefIn) =>
    request<CreateBriefResponse>("/api/briefs", {
      method: "POST",
      body: JSON.stringify(brief),
    }),

  generate: (briefId: string, body: GenerateBody) =>
    request<Script>(`/api/briefs/${briefId}/generate`, {
      method: "POST",
      body: JSON.stringify(body),
    }),

  getScript: (scriptId: string) => request<Script>(`/api/scripts/${scriptId}`),

  editSegment: (
    scriptId: string,
    segmentId: string,
    patch: Record<string, unknown>
  ) =>
    request<Segment>(`/api/scripts/${scriptId}/segments/${segmentId}`, {
      method: "PATCH",
      body: JSON.stringify(patch),
    }),

  regenerateSegment: (
    scriptId: string,
    segmentId: string,
    body: { instructor_name: string; instruction?: string }
  ) =>
    request<Segment>(`/api/scripts/${scriptId}/segments/${segmentId}/regenerate`, {
      method: "POST",
      body: JSON.stringify(body),
    }),

  acceptCandidate: (scriptId: string, candidateId: string) =>
    request<Segment>(`/api/scripts/${scriptId}/segments/${candidateId}/accept`, {
      method: "POST",
    }),

  rejectCandidate: (scriptId: string, candidateId: string) =>
    request<Segment>(`/api/scripts/${scriptId}/segments/${candidateId}/reject`, {
      method: "POST",
    }),

  lockSegment: (scriptId: string, segmentId: string, locked: boolean) =>
    request<Segment>(`/api/scripts/${scriptId}/segments/${segmentId}/lock`, {
      method: "POST",
      body: JSON.stringify({ locked }),
    }),

  requestChanges: (scriptId: string, segmentId: string, instructor_name: string) =>
    request<Segment>(`/api/scripts/${scriptId}/segments/${segmentId}/request-changes`, {
      method: "POST",
      body: JSON.stringify({ instructor_name }),
    }),

  getDiff: (scriptId: string, segmentId: string) =>
    request<SegmentDiff>(`/api/scripts/${scriptId}/segments/${segmentId}/diff`),

  regenerateAll: (scriptId: string, body: { instructor_name: string; instruction?: string }) =>
    request<Script>(`/api/scripts/${scriptId}/regenerate-all`, {
      method: "POST",
      body: JSON.stringify(body),
    }),

  approve: (scriptId: string, body: { instructor_name: string; comment?: string }) =>
    request<Approval>(`/api/scripts/${scriptId}/approve`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
};
