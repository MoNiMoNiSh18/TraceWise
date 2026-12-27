import { useEffect, useMemo, useState } from "react";
import {
  Activity,
  Database,
  FileText,
  RefreshCw,
  Server,
  Workflow,
} from "lucide-react";

import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  telemetryApi,
  type LogEvent,
  type MetricPoint,
  type TraceSpan,
  type Service,
} from "../lib/api";

type TimeRange = "24h" | "7d" | "30d";

interface Props {
  services: Service[];
  servicesLoading: boolean;
  servicesError: string;
}

interface TelemetryData {
  logs: LogEvent[];
  metrics: MetricPoint[];
  traces: TraceSpan[];
  logTotal: number;
  metricTotal: number;
  traceTotal: number;
}

const emptyData: TelemetryData = {
  logs: [],
  metrics: [],
  traces: [],
  logTotal: 0,
  metricTotal: 0,
  traceTotal: 0,
};

function formatTime(timestamp: string) {
  const date = new Date(timestamp);

  if (Number.isNaN(date.getTime())) {
    return "Unknown";
  }

  return date.toLocaleString();
}

function formatBucket(timestamp: string, range: TimeRange) {
  const date = new Date(timestamp);

  if (range === "24h") {
    return date.toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  return date.toLocaleDateString([], {
    month: "short",
    day: "numeric",
  });
}

function EventCountCard({
  total,
  loading,
  error,
}: {
  total: number;
  loading: boolean;
  error: string;
}) {
  return (
    <div className="rounded-xl border border-slate-800 bg-[#111c2e] p-5">
      <div className="flex items-center justify-between">
        <p className="text-sm text-slate-400">Telemetry events</p>
        <div className="rounded-lg bg-violet-400/10 p-2 text-violet-400">
          <Database size={19} />
        </div>
      </div>

      <p className="mt-4 text-3xl font-semibold tracking-tight text-white">
        {loading ? "..." : error ? "—" : total.toLocaleString()}
      </p>

      <p className="mt-2 text-xs text-slate-500">
        {loading
          ? "Loading telemetry..."
          : "Logs, metrics and trace spans"}
      </p>
    </div>
  );
}

function LogLevelBadge({ level }: { level: LogEvent["level"] }) {
  const styles: Record<LogEvent["level"], string> = {
    DEBUG: "bg-slate-500/10 text-slate-400",
    INFO: "bg-blue-500/10 text-blue-400",
    WARNING: "bg-yellow-500/10 text-yellow-400",
    ERROR: "bg-orange-500/10 text-orange-400",
    CRITICAL: "bg-red-500/10 text-red-400",
  };

  return (
    <span
      className={`rounded-md px-2 py-1 text-xs font-medium ${styles[level]}`}
    >
      {level}
    </span>
  );
}

export default function TelemetryDashboard({
  services,
  servicesLoading,
  servicesError,
}: Props) {
  const [data, setData] = useState<TelemetryData>(emptyData);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selectedService, setSelectedService] = useState("all");
  const [timeRange, setTimeRange] = useState<TimeRange>("30d");
  const [refreshCount, setRefreshCount] = useState(0);

  useEffect(() => {
    if (servicesLoading) return;

    if (servicesError) {
      setLoading(false);
      setError("Unable to load services required for telemetry lookup.");
      return;
    }

    const selectedServices =
      selectedService === "all"
        ? services
        : services.filter((service) => service.id === selectedService);

    if (selectedServices.length === 0) {
      setData(emptyData);
      setLoading(false);
      setError("");
      return;
    }

    let cancelled = false;

    async function loadTelemetry() {
      setLoading(true);
      setError("");

      try {
        const now = new Date();
        const rangeMilliseconds: Record<TimeRange, number> = {
          "24h": 24 * 60 * 60 * 1000,
          "7d": 7 * 24 * 60 * 60 * 1000,
          "30d": 30 * 24 * 60 * 60 * 1000,
        };

        const query = {
          start_time: new Date(
            now.getTime() - rangeMilliseconds[timeRange],
          ).toISOString(),
          end_time: now.toISOString(),
          limit: 500,
        };

        const results = await Promise.all(
          selectedServices.map(async (service) => {
            const [logs, metrics, traces] = await Promise.all([
              telemetryApi.logs(service.id, query),
              telemetryApi.metrics(service.id, query),
              telemetryApi.traces(service.id, query),
            ]);

            return { logs, metrics, traces };
          }),
        );

        if (cancelled) return;

        const nextData: TelemetryData = {
          logs: results.flatMap((result) => result.logs.items),
          metrics: results.flatMap((result) => result.metrics.items),
          traces: results.flatMap((result) => result.traces.items),
          logTotal: results.reduce(
            (sum, result) => sum + result.logs.total,
            0,
          ),
          metricTotal: results.reduce(
            (sum, result) => sum + result.metrics.total,
            0,
          ),
          traceTotal: results.reduce(
            (sum, result) => sum + result.traces.total,
            0,
          ),
        };

        nextData.logs.sort(
          (a, b) =>
            new Date(b.recorded_at).getTime() -
            new Date(a.recorded_at).getTime(),
        );

        nextData.metrics.sort(
          (a, b) =>
            new Date(b.recorded_at).getTime() -
            new Date(a.recorded_at).getTime(),
        );

        nextData.traces.sort(
          (a, b) =>
            new Date(b.started_at).getTime() -
            new Date(a.started_at).getTime(),
        );

        setData(nextData);
      } catch {
        if (!cancelled) {
          setError(
            "Unable to load telemetry. Check your API key and read permissions.",
          );
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    loadTelemetry();

    return () => {
      cancelled = true;
    };
  }, [
    services,
    servicesLoading,
    servicesError,
    selectedService,
    timeRange,
    refreshCount,
  ]);

  const totalEvents =
    data.logTotal + data.metricTotal + data.traceTotal;

  const serviceNames = useMemo(
    () => new Map(services.map((service) => [service.id, service.name])),
    [services],
  );

  const chartData = useMemo(() => {
    const buckets = new Map<string, number>();

    const timestamps = [
      ...data.logs.map((item) => item.recorded_at),
      ...data.metrics.map((item) => item.recorded_at),
      ...data.traces.map((item) => item.started_at),
    ];

    for (const timestamp of timestamps) {
      const date = new Date(timestamp);

      if (Number.isNaN(date.getTime())) continue;

      if (timeRange === "24h") {
        date.setMinutes(0, 0, 0);
      } else {
        date.setHours(0, 0, 0, 0);
      }

      const key = date.toISOString();
      buckets.set(key, (buckets.get(key) ?? 0) + 1);
    }

    return Array.from(buckets.entries())
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([timestamp, events]) => ({
        time: formatBucket(timestamp, timeRange),
        events,
      }));
  }, [data, timeRange]);

  const refresh = () => setRefreshCount((count) => count + 1);

  return (
    <div className="space-y-6 xl:col-span-2">
      <div className="grid gap-4 sm:grid-cols-3">
        <EventCountCard
          total={totalEvents}
          loading={loading || servicesLoading}
          error={error || servicesError}
        />

        <div className="rounded-xl border border-slate-800 bg-[#111c2e] p-5">
          <div className="flex items-center justify-between">
            <p className="text-sm text-slate-400">Log records</p>
            <FileText size={19} className="text-cyan-400" />
          </div>
          <p className="mt-4 text-3xl font-semibold text-white">
            {loading ? "..." : data.logTotal.toLocaleString()}
          </p>
          <p className="mt-2 text-xs text-slate-500">Stored log events</p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-[#111c2e] p-5">
          <div className="flex items-center justify-between">
            <p className="text-sm text-slate-400">Metric and trace records</p>
            <Workflow size={19} className="text-violet-400" />
          </div>
          <p className="mt-4 text-3xl font-semibold text-white">
            {loading
              ? "..."
              : (data.metricTotal + data.traceTotal).toLocaleString()}
          </p>
          <p className="mt-2 text-xs text-slate-500">
            Metric points and trace spans
          </p>
        </div>
      </div>

      <div className="rounded-xl border border-slate-800 bg-[#111c2e] p-5">
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="font-medium text-white">Telemetry activity</h3>
            <p className="mt-1 text-xs text-slate-500">
              Returned telemetry records grouped by time
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              value={selectedService}
              onChange={(event) => setSelectedService(event.target.value)}
              className="rounded-lg border border-slate-700 bg-[#0d1525] px-3 py-2 text-xs text-slate-300"
            >
              <option value="all">All services</option>
              {services.map((service) => (
                <option key={service.id} value={service.id}>
                  {service.name}
                </option>
              ))}
            </select>

            <select
              value={timeRange}
              onChange={(event) =>
                setTimeRange(event.target.value as TimeRange)
              }
              className="rounded-lg border border-slate-700 bg-[#0d1525] px-3 py-2 text-xs text-slate-300"
            >
              <option value="24h">Last 24 hours</option>
              <option value="7d">Last 7 days</option>
              <option value="30d">Last 30 days</option>
            </select>

            <button
              onClick={refresh}
              disabled={loading}
              aria-label="Refresh telemetry"
              className="rounded-lg border border-slate-700 p-2 text-cyan-400 hover:bg-slate-800 disabled:opacity-50"
            >
              <RefreshCw size={15} />
            </button>
          </div>
        </div>

        {loading ? (
          <div className="flex h-64 items-center justify-center text-sm text-slate-400">
            Loading telemetry...
          </div>
        ) : error ? (
          <div className="rounded-lg border border-red-500/20 bg-red-500/10 p-5">
            <p className="text-sm text-red-400">{error}</p>
            <button
              onClick={refresh}
              className="mt-3 text-xs text-cyan-400 hover:text-cyan-300"
            >
              Try again
            </button>
          </div>
        ) : chartData.length === 0 ? (
          <div className="flex h-64 flex-col items-center justify-center text-center">
            <Activity size={26} className="mb-3 text-slate-500" />
            <p className="text-sm text-slate-300">
              No telemetry records found for this period.
            </p>
            <p className="mt-2 text-xs text-slate-500">
              Try a longer time range or another service.
            </p>
          </div>
        ) : (
          <>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={chartData}>
                  <defs>
                    <linearGradient
                      id="liveEventGradient"
                      x1="0"
                      y1="0"
                      x2="0"
                      y2="1"
                    >
                      <stop
                        offset="0%"
                        stopColor="#22d3ee"
                        stopOpacity={0.3}
                      />
                      <stop
                        offset="95%"
                        stopColor="#22d3ee"
                        stopOpacity={0}
                      />
                    </linearGradient>
                  </defs>

                  <CartesianGrid
                    stroke="#263449"
                    strokeDasharray="3 3"
                    vertical={false}
                  />

                  <XAxis
                    dataKey="time"
                    stroke="#64748b"
                    tickLine={false}
                    axisLine={false}
                    fontSize={11}
                  />

                  <YAxis
                    allowDecimals={false}
                    stroke="#64748b"
                    tickLine={false}
                    axisLine={false}
                    fontSize={11}
                  />

                  <Tooltip
                    contentStyle={{
                      background: "#0d1525",
                      border: "1px solid #334155",
                      borderRadius: "10px",
                      color: "#e2e8f0",
                    }}
                  />

                  <Area
                    type="monotone"
                    dataKey="events"
                    name="Returned records"
                    stroke="#22d3ee"
                    strokeWidth={2}
                    fill="url(#liveEventGradient)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>

            <p className="mt-3 text-xs text-slate-500">
              Chart uses returned records, up to 500 per telemetry type
              per service. Event totals above use exact backend counts.
            </p>
          </>
        )}
      </div>

      <div className="rounded-xl border border-slate-800 bg-[#111c2e] p-5">
        <div className="mb-5 flex items-center justify-between">
          <div>
            <h3 className="font-medium text-white">Recent logs</h3>
            <p className="mt-1 text-xs text-slate-500">
              Latest log events from the selected services
            </p>
          </div>
          <span className="text-xs text-slate-500">
            {loading ? "..." : `${data.logs.length} loaded`}
          </span>
        </div>

        {loading ? (
          <div className="py-8 text-center text-sm text-slate-400">
            Loading logs...
          </div>
        ) : error ? (
          <p className="py-6 text-center text-sm text-red-400">
            Telemetry is unavailable.
          </p>
        ) : data.logs.length === 0 ? (
          <div className="py-8 text-center">
            <p className="text-sm text-slate-300">No log records found.</p>
            <p className="mt-2 text-xs text-slate-500">
              Log events will appear here when ingested.
            </p>
          </div>
        ) : (
          <div className="space-y-4">
            {data.logs.slice(0, 10).map((log) => (
              <div
                key={log.id}
                className="flex flex-col gap-2 border-b border-slate-800 pb-4 last:border-0 last:pb-0 sm:flex-row sm:items-start sm:justify-between"
              >
                <div className="min-w-0">
                  <div className="mb-2 flex flex-wrap items-center gap-2">
                    <LogLevelBadge level={log.level} />
                    <span className="text-xs text-slate-500">
                      {serviceNames.get(log.service_id) ?? "Unknown service"}
                    </span>
                  </div>

                  <p className="break-words text-sm text-slate-300">
                    {log.message}
                  </p>
                </div>

                <span className="shrink-0 text-xs text-slate-500">
                  {formatTime(log.recorded_at)}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="flex items-center gap-2 text-xs text-slate-500">
        <Server size={14} />
        Telemetry is scoped to services accessible through your API key.
      </div>
    </div>
  );
}