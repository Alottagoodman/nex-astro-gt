export interface OriginSocketAttachment {
  role: "origin";
  laneId: string;
  connectedAt: number;
  lastActivityAt: number;
}

export interface TunnelHttpRequestFrame {
  type: "http_request";
  id: string;
  request_id: string;
  method: string;
  path: string;
  headers: Record<string, string>;
  body: string;
  body_b64: string;
  is_base64: boolean;
  timestamp: number;
}

export interface TunnelHttpResponseFrame {
  type?: string;
  id?: string;
  request_id?: string;
  status?: number;
  headers?: Record<string, string>;
  body?: string;
  body_b64?: string;
  is_base64?: boolean;
  error?: string;
}

export interface PendingRequestSlot {
  requestId: string;
  laneId: string;
  resolve: (response: Response) => void;
  timerId: ReturnType<typeof setTimeout>;
  createdAt: number;
}
