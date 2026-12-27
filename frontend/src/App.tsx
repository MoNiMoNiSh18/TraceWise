import {
  Activity,
  AlertTriangle,
  Bell,
  ChevronDown,
  Clock3,
  Cloud,
  GitBranch,
  LayoutDashboard,
  Search,
  Server,
  Settings,
  ShieldCheck,
  Workflow
} from "lucide-react";


import HealthConnection from "./components/HealthConnection";
import AuthGate from "./components/AuthGate";
import { useEffect, useMemo, useState } from "react";
import {
  incidentsApi,
  servicesApi,
  anomaliesApi,
  type Incident,
  type Service,
  type Anomaly,
} from "./lib/api";
import TelemetryDashboard from "./components/TelemetryDashboard";
import IncidentWorkspace from "./components/IncidentWorkspace";
import DependenciesPage from "./components/DependenciesPage";


const navigation = [
  { label: "Overview", icon: LayoutDashboard },
  { label: "Services", icon: Server },
  { label: "Telemetry", icon: Activity },
  { label: "Anomalies", icon: AlertTriangle },
  { label: "Incidents", icon: Workflow },
  { label: "Dependencies", icon: GitBranch },
] as const;

type PageName = (typeof navigation)[number]["label"];

function Sidebar({
  activePage,
  onNavigate,
}: {
  activePage: PageName;
  onNavigate: (page: PageName) => void;
}) {
  return (
    <aside className="flex w-64 shrink-0 flex-col border-r border-slate-800 bg-[#0d1525] px-4 py-6">
      <div className="mb-10 flex items-center gap-3 px-2">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-cyan-400/10 text-cyan-400">
          <Activity size={23} />
        </div>
        <div>
          <h1 className="text-lg font-bold tracking-wide text-white">
            TraceWise
          </h1>
          <p className="text-xs text-slate-500">Cloud Intelligence</p>
        </div>
      </div>

      <p className="mb-3 px-3 text-xs font-semibold uppercase tracking-widest text-slate-500">
        Workspace
      </p>

      <nav className="space-y-1">
        {navigation.map((item) => {
          const Icon = item.icon;
          const active = activePage === item.label;

          return (
            <button
              key={item.label}
              onClick={() => onNavigate(item.label)}
              className={`flex w-full items-center gap-3 rounded-lg px-3 py-3 text-left text-sm transition ${
                active
                  ? "bg-cyan-400/10 font-medium text-cyan-400"
                  : "text-slate-400 hover:bg-slate-800/70 hover:text-slate-200"
              }`}
            >
              <Icon size={18} />
              {item.label}
            </button>
          );
        })}
      </nav>

      <div className="mt-auto">
        <div className="mb-5 rounded-xl border border-slate-800 bg-slate-900/60 p-4">
          <div className="mb-2 flex items-center gap-2 text-sm text-slate-300">
            <ShieldCheck size={17} className="text-cyan-400" />
            Reliability insights
          </div>
          <p className="text-xs leading-5 text-slate-500">
            Understand system behavior through telemetry and explainable
            investigations.
          </p>
        </div>

        <div className="flex items-center gap-3 rounded-lg px-3 py-3 text-sm text-slate-400">
          <Settings size={18} />
          Settings
        </div>
      </div>
    </aside>
  );
}


function MetricCard({
  title,
  value,
  detail,
  icon: Icon,
  accent,
}: {
  title: string;
  value: string;
  detail: string;
  icon: React.ElementType;
  accent: string;
}) {
  return (
    
    <div className="rounded-xl border border-slate-800 bg-[#111c2e] p-5">
      <div className="flex items-center justify-between">
        <p className="text-sm text-slate-400">{title}</p>
        <div className={`rounded-lg p-2 ${accent}`}>
          <Icon size={19} />
        </div>
      </div>
      <p className="mt-4 text-3xl font-semibold tracking-tight text-white">
        {value}
      </p>
      <p className="mt-2 text-xs text-slate-500">{detail}</p>
    </div>
  );
}


function SeverityBadge({ severity }: { severity: string }) {
  const styles: Record<string, string> = {
    CRITICAL: "bg-red-500/15 text-red-300",
    HIGH: "bg-red-400/10 text-red-400",
    MEDIUM: "bg-amber-400/10 text-amber-400",
    LOW: "bg-sky-400/10 text-sky-400",
  };

  return (
    <span
      className={`rounded-full px-2.5 py-1 text-xs font-medium ${
        styles[severity] ?? "bg-slate-700 text-slate-300"
      }`}
    >
      {severity}
    </span>
  );
}

function formatIncidentTime(timestamp: string) {
  const date = new Date(timestamp);

  if (Number.isNaN(date.getTime())) {
    return "Unknown";
  }

  return date.toLocaleString();
}

function AnomalySeverityBadge({
  severity,
}: {
  severity: Anomaly["severity"];
}) {
  const styles: Record<Anomaly["severity"], string> = {
    LOW: "bg-slate-500/10 text-slate-400",
    MEDIUM: "bg-yellow-500/10 text-yellow-400",
    HIGH: "bg-orange-500/10 text-orange-400",
    CRITICAL: "bg-red-500/10 text-red-400",
  };

  return (
    <span
      className={`rounded-md px-2 py-1 text-xs font-medium ${styles[severity]}`}
    >
      {severity}
    </span>
  );
}

function AnomalyStatusBadge({
  status,
}: {
  status: Anomaly["status"];
}) {
  const styles: Record<Anomaly["status"], string> = {
    OPEN: "bg-red-500/10 text-red-400",
    ACKNOWLEDGED: "bg-blue-500/10 text-blue-400",
    RESOLVED: "bg-emerald-500/10 text-emerald-400",
  };

  return (
    <span
      className={`rounded-md px-2 py-1 text-xs font-medium ${styles[status]}`}
    >
      {status}
    </span>
  );
}


function Dashboard() {
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [incidentTotal, setIncidentTotal] = useState(0);
  const [incidentsLoading, setIncidentsLoading] = useState(true);
  const [incidentsError, setIncidentsError] = useState("");
  const [refreshCount, setRefreshCount] = useState(0);

  const [services, setServices] = useState<Service[]>([]);
  const [serviceTotal, setServiceTotal] = useState(0);
  const [servicesLoading, setServicesLoading] = useState(true);
  const [servicesError, setServicesError] = useState("");
  const [serviceRefreshCount, setServiceRefreshCount] = useState(0);

  const [anomalies, setAnomalies] = useState<Anomaly[]>([]);
  const [anomalyTotal, setAnomalyTotal] = useState(0);
  const [anomaliesLoading, setAnomaliesLoading] = useState(true);
  const [anomaliesError, setAnomaliesError] = useState("");
  const [anomalyRefreshCount, setAnomalyRefreshCount] = useState(0);


const [anomalySeverityFilter, setAnomalySeverityFilter] =
  useState<"ALL" | Anomaly["severity"]>("ALL");

const [anomalyStatusFilter, setAnomalyStatusFilter] =
  useState<"ALL" | Anomaly["status"]>("ALL");

const [anomalyServiceFilter, setAnomalyServiceFilter] =
  useState("ALL");

const [anomalySort, setAnomalySort] = useState<
  "NEWEST" | "OLDEST" | "HIGHEST_SCORE" | "LOWEST_SCORE"
>("NEWEST");

  const [activePage, setActivePage] = useState<PageName>("Overview");
  const [selectedIncidentId, setSelectedIncidentId] =
    useState<string | null>(null);

  const selectedIncident =
    incidents.find((incident) => incident.id === selectedIncidentId) ?? null;

  // --------------------------------------------------
  // Load incidents
  // --------------------------------------------------

  useEffect(() => {
    let cancelled = false;

    async function loadIncidents() {
      setIncidentsLoading(true);
      setIncidentsError("");

      try {
        const result = await incidentsApi.list(500);

        if (!cancelled) {
          setIncidents(result.items);
          setIncidentTotal(result.total);
        }
      } catch {
        if (!cancelled) {
          setIncidentsError(
            "Unable to load incidents. Check your connection and API permissions.",
          );
        }
      } finally {
        if (!cancelled) {
          setIncidentsLoading(false);
        }
      }
    }

    void loadIncidents();

    return () => {
      cancelled = true;
    };
  }, [refreshCount]);

  // --------------------------------------------------
  // Load services
  // --------------------------------------------------

  useEffect(() => {
    let cancelled = false;

    async function loadServices() {
      setServicesLoading(true);
      setServicesError("");

      try {
        const result = await servicesApi.list(100);

        if (!cancelled) {
          setServices(result.items);
          setServiceTotal(result.total);
        }
      } catch {
        if (!cancelled) {
          setServicesError(
            "Unable to load services. Check your API key and permissions.",
          );
        }
      } finally {
        if (!cancelled) {
          setServicesLoading(false);
        }
      }
    }

    void loadServices();

    return () => {
      cancelled = true;
    };
  }, [serviceRefreshCount]);

  // --------------------------------------------------
  // Load anomalies across registered services
  // --------------------------------------------------

  useEffect(() => {
    if (servicesLoading) return;

    if (servicesError) {
      setAnomaliesLoading(false);
      setAnomaliesError(
        "Unable to load services required for anomaly lookup.",
      );
      return;
    }

    if (services.length === 0) {
      setAnomalies([]);
      setAnomalyTotal(0);
      setAnomaliesLoading(false);
      setAnomaliesError("");
      return;
    }

    let cancelled = false;

    async function loadAnomalies() {
      setAnomaliesLoading(true);
      setAnomaliesError("");

      try {
        const results = await Promise.all(
          services.map((service) =>
            anomaliesApi.listForService(service.id, 500),
          ),
        );

        if (!cancelled) {
          const allAnomalies = results.flatMap(
            (result) => result.items,
          );

          allAnomalies.sort(
            (a, b) =>
              new Date(b.detected_at).getTime() -
              new Date(a.detected_at).getTime(),
          );

          setAnomalies(allAnomalies);

          setAnomalyTotal(
            results.reduce(
              (total, result) => total + result.total,
              0,
            ),
          );
        }
      } catch {
        if (!cancelled) {
          setAnomaliesError(
            "Unable to load anomalies. Check your API key and permissions.",
          );
        }
      } finally {
        if (!cancelled) {
          setAnomaliesLoading(false);
        }
      }
    }

    void loadAnomalies();

    return () => {
      cancelled = true;
    };
  }, [
    services,
    servicesLoading,
    servicesError,
    anomalyRefreshCount,
  ]);

  // --------------------------------------------------
  // Dashboard calculations
  // --------------------------------------------------

  const activeIncidentCount = incidents.filter(
    (incident) =>
      incident.status === "OPEN" ||
      incident.status === "INVESTIGATING",
  ).length;
  const filteredAnomalies = useMemo(() => {
  const filtered = anomalies.filter((anomaly) => {
    const matchesSeverity =
      anomalySeverityFilter === "ALL" ||
      anomaly.severity === anomalySeverityFilter;

    const matchesStatus =
      anomalyStatusFilter === "ALL" ||
      anomaly.status === anomalyStatusFilter;

    const matchesService =
      anomalyServiceFilter === "ALL" ||
      anomaly.service_id === anomalyServiceFilter;

    return matchesSeverity && matchesStatus && matchesService;
  });

  filtered.sort((a, b) => {
    switch (anomalySort) {
      case "OLDEST":
        return (
          new Date(a.detected_at).getTime() -
          new Date(b.detected_at).getTime()
        );

      case "HIGHEST_SCORE":
        return b.score - a.score;

      case "LOWEST_SCORE":
        return a.score - b.score;

      case "NEWEST":
      default:
        return (
          new Date(b.detected_at).getTime() -
          new Date(a.detected_at).getTime()
        );
    }
  });

  return filtered;
}, [
  anomalies,
  anomalySeverityFilter,
  anomalyStatusFilter,
  anomalyServiceFilter,
  anomalySort,
]);
  // --------------------------------------------------
  // Shared incident table
  // --------------------------------------------------

  const renderIncidentTable = () => (
    <div className="rounded-xl border border-slate-800 bg-[#111c2e] p-5">
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="font-medium text-white">
            {activePage === "Overview"
              ? "Recent incidents"
              : "All incidents"}
          </h3>
          <p className="mt-1 text-xs text-slate-500">
            Live incidents from your TraceWise workspace
          </p>
        </div>

        <div className="flex items-center gap-3">
          <span className="text-xs text-slate-400">
            {incidentTotal} total
          </span>

          <button
            onClick={() =>
              setRefreshCount((count) => count + 1)
            }
            disabled={incidentsLoading}
            className="rounded-lg border border-slate-700 px-3 py-1.5 text-xs text-cyan-400 transition hover:bg-slate-800 disabled:opacity-50"
          >
            {incidentsLoading ? "Refreshing..." : "Refresh"}
          </button>
        </div>
      </div>

      {incidentsLoading ? (
        <div className="py-12 text-center text-sm text-slate-400">
          Loading incidents from TraceWise...
        </div>
      ) : incidentsError ? (
        <div className="rounded-lg border border-red-500/20 bg-red-500/10 p-5 text-center">
          <p className="text-sm text-red-400">
            {incidentsError}
          </p>

          <button
            onClick={() =>
              setRefreshCount((count) => count + 1)
            }
            className="mt-3 text-xs text-cyan-400 hover:text-cyan-300"
          >
            Try again
          </button>
        </div>
      ) : incidents.length === 0 ? (
        <div className="py-12 text-center">
          <p className="text-sm text-slate-300">
            No incidents found.
          </p>
          <p className="mt-2 text-xs text-slate-500">
            Incidents will appear here when TraceWise correlates anomalies.
          </p>
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[650px] text-left text-sm">
            <thead className="text-xs text-slate-500">
              <tr className="border-b border-slate-800">
                <th className="pb-3 font-medium">Incident</th>
                <th className="pb-3 font-medium">Severity</th>
                <th className="pb-3 font-medium">Status</th>
                <th className="pb-3 font-medium">Evidence</th>
                <th className="pb-3 font-medium">Started</th>
              </tr>
            </thead>

            <tbody>
              {incidents.map((incident) => (
                <tr
                  key={incident.id}
                  className="border-b border-slate-800/70 last:border-0"
                >
                  <td className="py-4 pr-4">
                    <button
                      onClick={() =>
                        setSelectedIncidentId(incident.id)
                      }
                      className="text-left font-medium text-slate-200 transition hover:text-cyan-400"
                    >
                      {incident.title}
                    </button>

                    <button
                        onClick={() => setSelectedIncidentId(incident.id)}
                        className="mt-1 block text-xs text-cyan-500 transition hover:text-cyan-300"
                      >
                        {selectedIncidentId === incident.id
                          ? "Investigation selected"
                          : "View investigation →"}
                      </button>

                    <p className="mt-1 text-xs text-slate-500">
                      ID: {incident.id.slice(0, 8)}
                    </p>
                  </td>

                  <td className="py-4">
                    <SeverityBadge severity={incident.severity} />
                  </td>

                  <td className="py-4">
                    <span className="text-xs text-slate-300">
                      {incident.status.replace("_", " ")}
                    </span>
                  </td>

                  <td className="py-4 text-slate-400">
                    {incident.evidence_count}
                  </td>

                  <td className="py-4 text-xs text-slate-500">
                    {formatIncidentTime(incident.started_at)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {selectedIncident && (
        <div className="mt-6 border-t border-slate-800 pt-6">
          <IncidentWorkspace
            incident={selectedIncident}
            services={services}
            onClose={() => setSelectedIncidentId(null)}
            onRefresh={() =>
              setRefreshCount((count) => count + 1)
            }
          />
        </div>
      )}
    </div>
  );

  // --------------------------------------------------
  // Shared anomalies table
  // --------------------------------------------------

  
const renderAnomaliesTable = () => (
  <div className="rounded-xl border border-slate-800 bg-[#111c2e] p-5">
    <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
      <div>
        <h3 className="font-medium text-white">
          Detected anomalies
        </h3>
        <p className="mt-1 text-xs text-slate-500">
          Statistical anomaly observations from your services
        </p>
      </div>

      <button
        onClick={() =>
          setAnomalyRefreshCount((count) => count + 1)
        }
        disabled={anomaliesLoading}
        className="text-xs text-cyan-400 hover:text-cyan-300 disabled:opacity-50"
      >
        {anomaliesLoading ? "Refreshing..." : "Refresh"}
      </button>
    </div>

    {anomaliesLoading ? (
      <div className="py-8 text-center text-sm text-slate-400">
        Loading anomalies...
      </div>
    ) : anomaliesError ? (
      <div className="rounded-lg border border-red-500/20 bg-red-500/10 p-4">
        <p className="text-sm text-red-400">
          {anomaliesError}
        </p>

        <button
          onClick={() =>
            setAnomalyRefreshCount((count) => count + 1)
          }
          className="mt-3 text-xs text-cyan-400 hover:text-cyan-300"
        >
          Try again
        </button>
      </div>
    ) : anomalies.length === 0 ? (
      <div className="py-8 text-center">
        <p className="text-sm text-slate-300">
          No anomalies found.
        </p>
        <p className="mt-2 text-xs text-slate-500">
          Detected anomalies will appear here when available.
        </p>
      </div>
    ) : (
      <>
        {/* Filters and sorting */}

        <div className="mb-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <div>
            <label className="mb-2 block text-xs text-slate-400">
              Severity
            </label>

            <select
              value={anomalySeverityFilter}
              onChange={(event) =>
                setAnomalySeverityFilter(
                  event.target.value as
                    | "ALL"
                    | Anomaly["severity"],
                )
              }
              className="w-full rounded-lg border border-slate-700 bg-[#0b1120] px-3 py-2 text-sm text-slate-200 outline-none focus:border-cyan-500"
            >
              <option value="ALL">All severities</option>
              <option value="CRITICAL">Critical</option>
              <option value="HIGH">High</option>
              <option value="MEDIUM">Medium</option>
              <option value="LOW">Low</option>
            </select>
          </div>

          <div>
            <label className="mb-2 block text-xs text-slate-400">
              Service
            </label>

            <select
              value={anomalyServiceFilter}
              onChange={(event) =>
                setAnomalyServiceFilter(event.target.value)
              }
              className="w-full rounded-lg border border-slate-700 bg-[#0b1120] px-3 py-2 text-sm text-slate-200 outline-none focus:border-cyan-500"
            >
              <option value="ALL">All services</option>

              {services.map((service) => (
                <option key={service.id} value={service.id}>
                  {service.name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-2 block text-xs text-slate-400">
              Status
            </label>

            <select
              value={anomalyStatusFilter}
              onChange={(event) =>
                setAnomalyStatusFilter(
                  event.target.value as
                    | "ALL"
                    | Anomaly["status"],
                )
              }
              className="w-full rounded-lg border border-slate-700 bg-[#0b1120] px-3 py-2 text-sm text-slate-200 outline-none focus:border-cyan-500"
            >
              <option value="ALL">All statuses</option>
              <option value="OPEN">Open</option>
              <option value="ACKNOWLEDGED">Acknowledged</option>
              <option value="RESOLVED">Resolved</option>
            </select>
          </div>

          <div>
            <label className="mb-2 block text-xs text-slate-400">
              Sort by
            </label>

            <select
              value={anomalySort}
              onChange={(event) =>
                setAnomalySort(
                  event.target.value as
                    | "NEWEST"
                    | "OLDEST"
                    | "HIGHEST_SCORE"
                    | "LOWEST_SCORE",
                )
              }
              className="w-full rounded-lg border border-slate-700 bg-[#0b1120] px-3 py-2 text-sm text-slate-200 outline-none focus:border-cyan-500"
            >
              <option value="NEWEST">Newest first</option>
              <option value="OLDEST">Oldest first</option>
              <option value="HIGHEST_SCORE">Highest score</option>
              <option value="LOWEST_SCORE">Lowest score</option>
            </select>
          </div>
        </div>

        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <p className="text-xs text-slate-400">
            Showing {Math.min(filteredAnomalies.length, 20)} of{" "}
            {filteredAnomalies.length} matching anomalies
          </p>

          <button
            onClick={() => {
              setAnomalySeverityFilter("ALL");
              setAnomalyStatusFilter("ALL");
              setAnomalyServiceFilter("ALL");
              setAnomalySort("NEWEST");
            }}
            className="text-xs text-cyan-400 hover:text-cyan-300"
          >
            Reset filters
          </button>
        </div>

        {filteredAnomalies.length === 0 ? (
          <div className="rounded-lg border border-slate-800 py-10 text-center">
            <p className="text-sm text-slate-300">
              No matching anomalies.
            </p>
            <p className="mt-2 text-xs text-slate-500">
              Try changing your filters.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[750px] text-left text-sm">
              <thead>
                <tr className="border-b border-slate-800 text-xs text-slate-500">
                  <th className="pb-3 pr-4 font-medium">
                    Observation
                  </th>
                  <th className="pb-3 pr-4 font-medium">
                    Service
                  </th>
                  <th className="pb-3 pr-4 font-medium">
                    Severity
                  </th>
                  <th className="pb-3 pr-4 font-medium">
                    Status
                  </th>
                  <th className="pb-3 pr-4 font-medium">
                    Score
                  </th>
                  <th className="pb-3 font-medium">
                    Detected
                  </th>
                </tr>
              </thead>

              <tbody>
                {filteredAnomalies.slice(0, 20).map((anomaly) => (
                  <tr
                    key={anomaly.id}
                    className="border-b border-slate-800/70 last:border-0"
                  >
                    <td className="max-w-xs py-4 pr-4">
                      <p className="font-medium text-slate-200">
                        {anomaly.summary}
                      </p>
                      <p className="mt-1 text-xs text-slate-500">
                        {anomaly.anomaly_type}
                      </p>
                    </td>

                    <td className="py-4 pr-4 text-xs text-slate-400">
                      {services.find(
                        (service) =>
                          service.id === anomaly.service_id,
                      )?.name ?? "Unknown service"}
                    </td>

                    <td className="py-4 pr-4">
                      <AnomalySeverityBadge
                        severity={anomaly.severity}
                      />
                    </td>

                    <td className="py-4 pr-4">
                      <AnomalyStatusBadge
                        status={anomaly.status}
                      />
                    </td>

                    <td className="py-4 pr-4 font-mono text-xs text-slate-300">
                      {anomaly.score.toFixed(2)}
                    </td>

                    <td className="whitespace-nowrap py-4 text-xs text-slate-400">
                      {new Date(anomaly.detected_at).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {filteredAnomalies.length > 20 && (
          <p className="mt-4 text-xs text-slate-500">
            Displaying the 20 most recent matching observations.
          </p>
        )}

        {anomalyTotal > anomalies.length && (
          <p className="mt-2 text-xs text-slate-500">
            {anomalies.length} of {anomalyTotal} anomalies loaded from the API.
          </p>
        )}
      </>
    )}
  </div>
);


  // --------------------------------------------------
  // Main dashboard layout
  // --------------------------------------------------

  return (
    <div className="flex min-h-screen bg-[#0b1120] text-slate-200">
      <Sidebar
        activePage={activePage}
        onNavigate={(page) => {
          setActivePage(page);
          setSelectedIncidentId(null);
        }}
      />

      <main className="min-w-0 flex-1 px-5 py-6 md:px-8">
        {/* Header */}

        <header className="mb-8 flex flex-wrap items-center justify-between gap-4">
          <HealthConnection />

          <div>
            <div className="flex items-center gap-2 text-sm text-slate-500">
              <Cloud size={15} />
              TraceWise Workspace
              <span>/</span>
              Development
            </div>

            <h2 className="mt-2 text-2xl font-semibold text-white">
              {activePage === "Overview"
                ? "System overview"
                : activePage}
            </h2>

            <p className="mt-1 text-sm text-slate-500">
              {{
                Overview:
                  "Monitor your services and investigate system reliability.",
                Services:
                  "Registered services and their environment information.",
                Telemetry:
                  "Explore logs, metrics, and distributed trace spans.",
                Anomalies:
                  "Review statistical anomaly observations across services.",
                Incidents:
                  "Manage incidents and investigate their root causes.",
                Dependencies:
                  "Explore configured service relationships.",
              }[activePage]}
            </p>
          </div>

          <div className="flex items-center gap-3">
            <button
              aria-label="Search"
              className="rounded-lg border border-slate-800 p-2.5 text-slate-400"
            >
              <Search size={18} />
            </button>

            <button
              aria-label="Notifications"
              className="rounded-lg border border-slate-800 p-2.5 text-slate-400"
            >
              <Bell size={18} />
            </button>

            <div className="flex items-center gap-2 rounded-lg border border-slate-800 px-3 py-2 text-sm text-slate-300">
              Development
              <ChevronDown size={15} />
            </div>
          </div>
        </header>

        {/* OVERVIEW PAGE */}

        {activePage === "Overview" && (
          <>
            <div className="mb-6 flex items-center justify-between">
              <div>
                <h3 className="font-medium text-white">
                  Platform metrics
                </h3>
                <p className="mt-1 text-xs text-slate-500">
                  Live service, incident and anomaly data
                </p>
              </div>

              <span className="rounded-md border border-slate-800 px-3 py-1.5 text-xs text-slate-400">
                Development environment
              </span>
            </div>

            <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
              <MetricCard
                title="Services monitored"
                value={
                  servicesLoading
                    ? "..."
                    : servicesError
                      ? "—"
                      : String(serviceTotal)
                }
                detail="Registered services in your workspace"
                icon={Server}
                accent="bg-cyan-400/10 text-cyan-400"
              />

              <MetricCard
                title="Active incidents"
                value={
                  incidentsLoading
                    ? "..."
                    : incidentsError
                      ? "—"
                      : String(activeIncidentCount)
                }
                detail="Open or investigating · up to 500 loaded"
                icon={AlertTriangle}
                accent="bg-red-400/10 text-red-400"
              />

              <MetricCard
                title="Detected anomalies"
                value={
                  anomaliesLoading
                    ? "..."
                    : anomaliesError
                      ? "—"
                      : String(anomalyTotal)
                }
                detail="Across registered services"
                icon={AlertTriangle}
                accent="bg-amber-400/10 text-amber-400"
              />
            </section>

            <section className="mt-6">
              <TelemetryDashboard
                services={services}
                servicesLoading={servicesLoading}
                servicesError={servicesError}
              />
            </section>

            <section className="mt-6 rounded-xl border border-slate-800 bg-[#111c2e] p-5">
              <div className="mb-5 flex items-center justify-between gap-3">
                <div>
                  <h3 className="font-medium text-white">
                    Registered services
                  </h3>
                  <p className="mt-1 text-xs text-slate-500">
                    Live services from your TraceWise workspace
                  </p>
                </div>

                <span className="text-xs text-slate-400">
                  {servicesLoading ? "..." : serviceTotal}
                </span>
              </div>

              {servicesLoading ? (
                <div className="py-8 text-center text-sm text-slate-400">
                  Loading services...
                </div>
              ) : servicesError ? (
                <div className="rounded-lg border border-red-500/20 bg-red-500/10 p-4">
                  <p className="text-sm text-red-400">
                    {servicesError}
                  </p>
                  <button
                    onClick={() =>
                      setServiceRefreshCount((count) => count + 1)
                    }
                    className="mt-3 text-xs text-cyan-400 hover:text-cyan-300"
                  >
                    Try again
                  </button>
                </div>
              ) : services.length === 0 ? (
                <div className="py-8 text-center">
                  <p className="text-sm text-slate-300">
                    No registered services found.
                  </p>
                  <p className="mt-2 text-xs text-slate-500">
                    Services will appear here when registered in TraceWise.
                  </p>
                </div>
              ) : (
                <>
                  <div className="space-y-5">
                    {services.map((service) => (
                      <div
                        key={service.id}
                        className="border-b border-slate-800 pb-4 last:border-0 last:pb-0"
                      >
                        <div className="flex items-center gap-3">
                          <div className="rounded-md bg-slate-800 p-2 text-slate-400">
                            <Server size={16} />
                          </div>

                          <div className="min-w-0">
                            <p className="truncate text-sm font-medium text-slate-200">
                              {service.name}
                            </p>
                            <p className="text-xs text-slate-500">
                              {service.service_type ||
                                "Unspecified service type"}
                            </p>
                          </div>
                        </div>

                        <p className="mt-2 break-all text-xs text-slate-500">
                          Environment: {service.environment_id.slice(0, 8)}
                        </p>
                      </div>
                    ))}
                  </div>

                  {serviceTotal > services.length && (
                    <p className="mt-4 text-xs text-slate-500">
                      Showing {services.length} of {serviceTotal} services.
                    </p>
                  )}

                  <button
                    onClick={() =>
                      setServiceRefreshCount((count) => count + 1)
                    }
                    disabled={servicesLoading}
                    className="mt-4 text-xs text-cyan-400 hover:text-cyan-300 disabled:opacity-50"
                  >
                    Refresh services
                  </button>
                </>
              )}
            </section>

            <section className="mt-6">
              {renderAnomaliesTable()}
            </section>

            <section className="mt-6">
              {renderIncidentTable()}
            </section>
          </>
        )}

        {/* SERVICES PAGE */}

        {activePage === "Services" && (
          <section className="mt-6 rounded-xl border border-slate-800 bg-[#111c2e] p-5">
            <div className="mb-5 flex items-center justify-between">
              <div>
                <h3 className="font-medium text-white">
                  Registered services
                </h3>
                <p className="mt-1 text-xs text-slate-500">
                  Services available in your authenticated workspace
                </p>
              </div>

              <button
                onClick={() =>
                  setServiceRefreshCount((count) => count + 1)
                }
                disabled={servicesLoading}
                className="text-xs text-cyan-400 disabled:opacity-50"
              >
                Refresh
              </button>
            </div>

            {servicesLoading ? (
              <p className="py-8 text-center text-sm text-slate-400">
                Loading services...
              </p>
            ) : servicesError ? (
              <p className="rounded-lg bg-red-500/10 p-4 text-sm text-red-400">
                {servicesError}
              </p>
            ) : services.length === 0 ? (
              <p className="py-8 text-center text-sm text-slate-400">
                No services found.
              </p>
            ) : (
              <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
                {services.map((service) => (
                  <div
                    key={service.id}
                    className="rounded-xl border border-slate-800 bg-slate-900/60 p-5"
                  >
                    <div className="flex items-center gap-3">
                      <Server
                        className="text-cyan-400"
                        size={20}
                      />
                      <div>
                        <h4 className="font-medium text-white">
                          {service.name}
                        </h4>
                        <p className="text-xs text-slate-500">
                          {service.service_type || "Unspecified type"}
                        </p>
                      </div>
                    </div>

                    <p className="mt-4 break-all text-xs text-slate-500">
                      Service ID: {service.id}
                    </p>

                    <p className="mt-2 text-xs text-slate-500">
                      Environment: {service.environment_id.slice(0, 8)}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </section>
        )}

        {/* TELEMETRY PAGE */}

        {activePage === "Telemetry" && (
          <div className="mt-6">
            <TelemetryDashboard
              services={services}
              servicesLoading={servicesLoading}
              servicesError={servicesError}
            />
          </div>
        )}

        {/* ANOMALIES PAGE */}

        {activePage === "Anomalies" && (
          <section className="mt-6">
            {renderAnomaliesTable()}
          </section>
        )}

        {/* INCIDENTS PAGE */}

        {activePage === "Incidents" && (
          <section className="mt-6">
            {renderIncidentTable()}
          </section>
        )}

        {/* DEPENDENCIES PAGE */}

        {activePage === "Dependencies" && (
          <DependenciesPage
            services={services}
            servicesLoading={servicesLoading}
            servicesError={servicesError}
          />
        )}

        {/* FOOTER */}

        <footer className="mt-8 flex flex-wrap items-center justify-between gap-2 border-t border-slate-800 pt-5 text-xs text-slate-600">
          <span>TraceWise · Cloud Reliability Intelligence</span>

          <span className="flex items-center gap-2">
            <Clock3 size={13} />
            Workspace dashboard · Live API data
          </span>
        </footer>
      </main>
    </div>
  );
}

export default function App() {
  return (
    <AuthGate>
      <Dashboard />
    </AuthGate>
  );
}