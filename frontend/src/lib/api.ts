import axios from "axios";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1";

// Kept only in JavaScript memory. Never persisted in browser storage.
let currentApiKey: string | null = null;

export function setApiKey(key: string) {
  currentApiKey = key;
}

export function clearApiKey() {
  currentApiKey = null;
}

export const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
  headers: {
    "Content-Type": "application/json",
  },
});

// Attach the key only when one has been supplied.
api.interceptors.request.use((config) => {
  if (currentApiKey) {
    config.headers.set("X-API-Key", currentApiKey);
  }

  return config;
});

export const healthApi = {
  check: async () => {
    const response = await api.get("/health");
    return response.data;
  },
};

export interface Incident {
  id: string;
  title: string;
  description: string | null;
  severity: "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
  status: "OPEN" | "INVESTIGATING" | "RESOLVED" | "CLOSED";
  started_at: string;
  resolved_at: string | null;
  evidence_count: number;
}

interface IncidentListResponse {
  total: number;
  limit: number;
  offset: number;
  items: Incident[];
}

export const incidentsApi = {
  list: async (limit = 500): Promise<IncidentListResponse> => {
    const response = await api.get<IncidentListResponse>("/incidents", {
      params: { limit },
    });

    return response.data;
  },
};


export interface Service {
  id: string;
  organization_id: string;
  environment_id: string;
  name: string;
  slug: string;
  description: string | null;
  service_type: string | null;
}

interface ServiceListResponse {
  total: number;
  limit: number;
  offset: number;
  items: Service[];
}

export const servicesApi = {
  list: async (limit = 100): Promise<ServiceListResponse> => {
    const response = await api.get<ServiceListResponse>("/services", {
      params: { limit },
    });

    return response.data;
  },
};

export interface LogEvent {
  id: string;
  service_id: string;
  level: "DEBUG" | "INFO" | "WARNING" | "ERROR" | "CRITICAL";
  message: string;
  recorded_at: string;
  attributes: Record<string, unknown>;
}

export interface MetricPoint {
  id: string;
  service_id: string;
  metric_name: string;
  value: number;
  unit: string | null;
  recorded_at: string;
  labels: Record<string, unknown>;
}

export interface TraceSpan {
  id: string;
  service_id: string;
  trace_id: string;
  span_id: string;
  parent_span_id: string | null;
  operation_name: string;
  started_at: string;
  ended_at: string | null;
  status: string;
  attributes: Record<string, unknown>;
}

interface TelemetryListResponse<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

interface TelemetryQuery {
  start_time: string;
  end_time: string;
  limit?: number;
}

export const telemetryApi = {
  logs: async (
    serviceId: string,
    query: TelemetryQuery,
  ): Promise<TelemetryListResponse<LogEvent>> => {
    const response = await api.get<TelemetryListResponse<LogEvent>>(
      "/telemetry/logs",
      {
        params: {
          service_id: serviceId,
          ...query,
        },
      },
    );

    return response.data;
  },

  metrics: async (
    serviceId: string,
    query: TelemetryQuery,
  ): Promise<TelemetryListResponse<MetricPoint>> => {
    const response = await api.get<TelemetryListResponse<MetricPoint>>(
      "/telemetry/metrics",
      {
        params: {
          service_id: serviceId,
          ...query,
        },
      },
    );

    return response.data;
  },

  traces: async (
    serviceId: string,
    query: TelemetryQuery,
  ): Promise<TelemetryListResponse<TraceSpan>> => {
    const response = await api.get<TelemetryListResponse<TraceSpan>>(
      "/telemetry/traces",
      {
        params: {
          service_id: serviceId,
          ...query,
        },
      },
    );

    return response.data;
  },
};

export interface Anomaly {
  id: string;
  organization_id: string;
  environment_id: string;
  service_id: string;
  anomaly_type: string;
  severity: "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
  status: "OPEN" | "ACKNOWLEDGED" | "RESOLVED";
  score: number;
  summary: string;
  detected_at: string;
  resolved_at: string | null;
  details: Record<string, unknown>;
}

interface AnomalyListResponse {
  total: number;
  limit: number;
  offset: number;
  items: Anomaly[];
}

export const anomaliesApi = {
  listForService: async (
    serviceId: string,
    limit = 500,
  ): Promise<AnomalyListResponse> => {
    const response = await api.get<AnomalyListResponse>("/anomalies", {
      params: {
        service_id: serviceId,
        limit,
      },
    });

    return response.data;
  },
};


export interface RootCauseCandidate {
  id: string;
  service_id: string | null;
  title: string;
  explanation: string;
  confidence_score: number;
  rank: number;
  evidence_ids: string[];
}

export interface RootCauseInvestigationResponse {
  incident_id: string;
  candidate_count: number;
  ranking_method: string;
  candidates: RootCauseCandidate[];
}

export interface TimelineEvent {
  id: string;
  event_type: string;
  timestamp: string;
  service_id: string | null;
  service_name: string | null;
  severity: string | null;
  source_type: string | null;
  source_id: string | null;
  summary: string;
  details: Record<string, unknown>;
}

export interface IncidentTimelineResponse {
  incident_id: string;
  incident_title: string;
  incident_status: string;
  incident_severity: string;
  started_at: string;
  event_count: number;
  events: TimelineEvent[];
  candidates: RootCauseCandidate[];
}

export interface IncidentHistoryEvent {
  id: string;
  incident_id: string;
  event_type: string;
  previous_status: string | null;
  new_status: string | null;
  description: string | null;
  actor_api_key_id: string | null;
  created_at: string;
}

export interface IncidentHistoryResponse {
  incident_id: string;
  events: IncidentHistoryEvent[];
}

export interface ServiceDependency {
  id: string;
  organization_id: string;
  environment_id: string;
  source_service_id: string;
  target_service_id: string;
  dependency_type: string;
  discovered_at: string;
  created_at: string;
  updated_at: string;
}

interface DependencyListResponse {
  total: number;
  limit: number;
  offset: number;
  items: ServiceDependency[];
}

export const investigationApi = {
  timeline: async (
    incidentId: string,
  ): Promise<IncidentTimelineResponse> => {
    const response = await api.get<IncidentTimelineResponse>(
      `/incidents/${incidentId}/timeline`,
    );
    return response.data;
  },

  rootCauses: async (
    incidentId: string,
  ): Promise<RootCauseInvestigationResponse> => {
    const response = await api.get<RootCauseInvestigationResponse>(
      `/incidents/${incidentId}/root-causes`,
    );
    return response.data;
  },

  investigate: async (
    incidentId: string,
    preWindowMinutes = 60,
    postWindowMinutes = 10,
  ): Promise<RootCauseInvestigationResponse> => {
    const response = await api.post<RootCauseInvestigationResponse>(
      `/incidents/${incidentId}/investigate`,
      {
        pre_window_minutes: preWindowMinutes,
        post_window_minutes: postWindowMinutes,
      },
    );
    return response.data;
  },
};

export const incidentLifecycleApi = {
  acknowledge: async (incidentId: string, description?: string) => {
    return api.post(`/incidents/${incidentId}/acknowledge`, {
      description,
    });
  },

  startInvestigation: async (
    incidentId: string,
    description?: string,
  ) => {
    return api.post(
      `/incidents/${incidentId}/lifecycle/investigate`,
      { description },
    );
  },

  resolve: async (incidentId: string, description?: string) => {
    return api.post(`/incidents/${incidentId}/resolve`, {
      description,
    });
  },

  reopen: async (incidentId: string, description?: string) => {
    return api.post(`/incidents/${incidentId}/reopen`, {
      description,
    });
  },

  close: async (incidentId: string, description?: string) => {
    return api.post(`/incidents/${incidentId}/close`, {
      description,
    });
  },

  history: async (
    incidentId: string,
  ): Promise<IncidentHistoryResponse> => {
    const response = await api.get<IncidentHistoryResponse>(
      `/incidents/${incidentId}/history`,
    );
    return response.data;
  },
};

export const dependenciesApi = {
  list: async (limit = 500): Promise<DependencyListResponse> => {
    const response = await api.get<DependencyListResponse>(
      "/dependencies",
      { params: { limit } },
    );
    return response.data;
  },

  create: async (payload: {
    environment_id: string;
    source_service_id: string;
    target_service_id: string;
    dependency_type: string;
  }): Promise<ServiceDependency> => {
    const response = await api.post<ServiceDependency>(
      "/dependencies",
      payload,
    );
    return response.data;
  },

  remove: async (dependencyId: string): Promise<void> => {
    await api.delete(`/dependencies/${dependencyId}`);
  },
};