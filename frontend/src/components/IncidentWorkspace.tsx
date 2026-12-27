import { useCallback, useEffect, useRef, useState } from "react";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Clock,
  GitBranch,
  Loader2,
  Play,
  RefreshCw,
  RotateCcw,
  ShieldCheck,
  X,
  XCircle,
} from "lucide-react";

import {
  dependenciesApi,
  incidentLifecycleApi,
  investigationApi,
  type Incident,
  type IncidentHistoryEvent,
  type IncidentTimelineResponse,
  type RootCauseCandidate,
  type Service,
  type ServiceDependency,
} from "../lib/api";

interface Props {
  incident: Incident;
  services: Service[];
  onClose: () => void;
  onRefresh: () => void;
}

function formatDate(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "Unknown"
    : date.toLocaleString();
}

function Panel({
  title,
  icon,
  children,
}: {
  title: string;
  icon: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <section className="rounded-xl border border-slate-800 bg-[#111c2e] p-5">
      <div className="mb-5 flex items-center gap-2">
        <span className="text-cyan-400">{icon}</span>
        <h3 className="font-medium text-white">{title}</h3>
      </div>
      {children}
    </section>
  );
}

function CandidateCard({
  candidate,
  services,
}:  {
  candidate: RootCauseCandidate;
  services: Service[];
}) {
  const service = services.find(
    (item) => item.id === candidate.service_id,
  );
const [expanded, setExpanded] = useState(false);
  return (
    <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-xs text-slate-500">
            Rank #{candidate.rank}
          </p>
          <h4 className="mt-1 font-medium text-slate-200">
            {candidate.title}
          </h4>
          <p className="mt-1 text-xs text-slate-500">
            {service?.name ?? "Service unavailable"}
          </p>
        </div>

        <div className="text-right">
          <p className="font-mono text-xl font-semibold text-cyan-400">
            {(candidate.confidence_score * 100).toFixed(1)}%
          </p>
          <p className="text-xs text-slate-500">
            Heuristic score
          </p>
        </div>
      </div>

      <p className="mt-3 text-sm leading-6 text-slate-400">
        {candidate.explanation}
      </p>

      <div className="mt-3">
  <button
    onClick={() => setExpanded((value) => !value)}
    className="text-xs text-cyan-400 transition hover:text-cyan-300"
  >
    {expanded ? "Hide" : "View"} supporting evidence (
    {candidate.evidence_ids.length})
  </button>

  {expanded && (
    <div className="mt-3 space-y-2">
      {candidate.evidence_ids.length === 0 ? (
        <p className="text-xs text-slate-500">
          No evidence references available.
        </p>
      ) : (
        candidate.evidence_ids.map((id) => (
          <div
            key={id}
            className="break-all rounded-md border border-slate-800 bg-slate-950/70 p-2 font-mono text-xs text-slate-400"
          >
            {id}
          </div>
        ))
      )}
    </div>
  )}
</div>
    </div>
  );
}

export default function IncidentWorkspace({
  incident,
  services,
  onClose,
  onRefresh,
}: Props) {
  const [timeline, setTimeline] =
    useState<IncidentTimelineResponse | null>(null);

  const [history, setHistory] =
    useState<IncidentHistoryEvent[]>([]);

  const [dependencies, setDependencies] =
    useState<ServiceDependency[]>([]);

  const [candidates, setCandidates] =
    useState<RootCauseCandidate[]>([]);
const refreshRequestId = useRef(0);
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState(false);
  const [error, setError] = useState("");
  const [actionMessage, setActionMessage] = useState("");
  const [expandedEventId, setExpandedEventId] = useState<string | null>(null,);
  const refreshWorkspace = useCallback(async () => {
  const requestId = ++refreshRequestId.current;

  setLoading(true);
  setError("");

  const results = await Promise.allSettled([
    investigationApi.timeline(incident.id),
    incidentLifecycleApi.history(incident.id),
    dependenciesApi.list(500),
    investigationApi.rootCauses(incident.id),
  ]);

  // Ignore results from an older refresh or a previous incident.
  if (requestId !== refreshRequestId.current) {
    return;
  }

  const [
    timelineResult,
    historyResult,
    dependencyResult,
    rootResult,
  ] = results;

  const failures: string[] = [];
  let timelineCandidates: RootCauseCandidate[] = [];

  if (timelineResult.status === "fulfilled") {
    setTimeline(timelineResult.value);
    timelineCandidates = timelineResult.value.candidates ?? [];
  } else {
    setTimeline(null);
    failures.push("incident timeline");
  }

  if (historyResult.status === "fulfilled") {
    setHistory(historyResult.value.events);
  } else {
    setHistory([]);
    failures.push("lifecycle history");
  }

  if (dependencyResult.status === "fulfilled") {
    setDependencies(dependencyResult.value.items);
  } else {
    setDependencies([]);
    failures.push("service dependencies");
  }

  if (rootResult.status === "fulfilled") {
    setCandidates(rootResult.value.candidates);
  } else {
    // Keep candidates supplied by the timeline if available.
    setCandidates(timelineCandidates);
    failures.push("root-cause rankings");
  }

  setError(
    failures.length > 0
      ? `Some investigation data could not be loaded: ${failures.join(", ")}. Use Refresh to try again.`
      : "",
  );

  setLoading(false);
}, [incident.id]);

useEffect(() => {
  void refreshWorkspace();

  return () => {
    // Invalidate any requests still running when this incident changes
    // or the workspace unmounts.
    refreshRequestId.current += 1;
  };
}, [refreshWorkspace]);

  async function runAction(
    action: () => Promise<unknown>,
    successMessage: string,
  ) {
    setActionLoading(true);
    setError("");
    setActionMessage("");

    try {
      await action();
      setActionMessage(successMessage);
      await refreshWorkspace();
      onRefresh();
    } catch (err: unknown) {
      const message =
        typeof err === "object" &&
        err !== null &&
        "response" in err
          ? (
              err as {
                response?: {
                  data?: { detail?: string };
                };
              }
            ).response?.data?.detail
          : null;

      setError(
        typeof message === "string"
          ? message
          : "The action could not be completed. Check the incident status and API permissions.",
      );
    } finally {
      setActionLoading(false);
    }
  }

  const serviceName = (serviceId: string | null) =>
    services.find((service) => service.id === serviceId)?.name ??
    "Unknown service";

  const incidentDependencies = dependencies.filter(
    (dependency) =>
      services.some(
        (service) =>
          service.id === dependency.source_service_id ||
          service.id === dependency.target_service_id,
      ),
  );

  const isClosed = incident.status === "CLOSED";
  const isResolved = incident.status === "RESOLVED";
  const isOpen = incident.status === "OPEN";
  const isInvestigating = incident.status === "INVESTIGATING";

  async function runRootCauseInvestigation() {
    await runAction(
      () => investigationApi.investigate(incident.id, 60, 10),
      "Root-cause investigation completed.",
    );
  }

  return (
    <div className="mt-6 space-y-6">
      <div className="rounded-xl border border-cyan-500/20 bg-[#111c2e] p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0">
            <div className="flex items-center gap-2 text-xs text-cyan-400">
              <Activity size={15} />
              INCIDENT INVESTIGATION
            </div>

            <h2 className="mt-2 text-xl font-semibold text-white">
              {incident.title}
            </h2>

            <p className="mt-2 break-all text-xs text-slate-500">
              {incident.id}
            </p>

            <div className="mt-3 flex flex-wrap gap-2 text-xs">
              <span className="rounded-md bg-slate-800 px-3 py-1 text-slate-300">
                {incident.severity}
              </span>
              <span className="rounded-md bg-slate-800 px-3 py-1 text-slate-300">
                {incident.status}
              </span>
              <span className="rounded-md bg-slate-800 px-3 py-1 text-slate-300">
                {incident.evidence_count} evidence records
              </span>
            </div>
          </div>

          <button
            onClick={onClose}
            className="rounded-lg border border-slate-700 p-2 text-slate-400 hover:bg-slate-800"
            aria-label="Close investigation"
          >
            <X size={18} />
          </button>
        </div>

        <div className="mt-5 flex flex-wrap gap-2">
          {isOpen && (
            <>
              <button
                disabled={actionLoading}
                onClick={() =>
                  runAction(
                    () =>
                      incidentLifecycleApi.acknowledge(
                        incident.id,
                        "Acknowledged from TraceWise dashboard.",
                      ),
                    "Incident acknowledged.",
                  )
                }
                className="rounded-lg bg-blue-500/10 px-3 py-2 text-xs text-blue-300 hover:bg-blue-500/20 disabled:opacity-50"
              >
                <ShieldCheck className="mr-2 inline" size={14} />
                Acknowledge
              </button>

              <button
                disabled={actionLoading}
                onClick={() =>
                  runAction(
                    () =>
                      incidentLifecycleApi.startInvestigation(
                        incident.id,
                        "Investigation started from TraceWise dashboard.",
                      ),
                    "Incident moved to investigating.",
                  )
                }
                className="rounded-lg bg-cyan-500/10 px-3 py-2 text-xs text-cyan-300 hover:bg-cyan-500/20 disabled:opacity-50"
              >
                <Play className="mr-2 inline" size={14} />
                Start investigation
              </button>
            </>
          )}

          {(isOpen || isInvestigating) && (
            <button
              disabled={actionLoading}
              onClick={() =>
                runAction(
                  () =>
                    incidentLifecycleApi.resolve(
                      incident.id,
                      "Resolved from TraceWise dashboard.",
                    ),
                  "Incident resolved.",
                )
              }
              className="rounded-lg bg-emerald-500/10 px-3 py-2 text-xs text-emerald-300 hover:bg-emerald-500/20 disabled:opacity-50"
            >
              <CheckCircle2 className="mr-2 inline" size={14} />
              Resolve
            </button>
          )}

          {isResolved && (
            <>
              <button
                disabled={actionLoading}
                onClick={() =>
                  runAction(
                    () =>
                      incidentLifecycleApi.reopen(
                        incident.id,
                        "Reopened from TraceWise dashboard.",
                      ),
                    "Incident reopened.",
                  )
                }
                className="rounded-lg bg-amber-500/10 px-3 py-2 text-xs text-amber-300 hover:bg-amber-500/20 disabled:opacity-50"
              >
                <RotateCcw className="mr-2 inline" size={14} />
                Reopen
              </button>

              <button
                disabled={actionLoading}
                onClick={() =>
                  runAction(
                    () =>
                      incidentLifecycleApi.close(
                        incident.id,
                        "Closed from TraceWise dashboard.",
                      ),
                    "Incident closed.",
                  )
                }
                className="rounded-lg bg-slate-700 px-3 py-2 text-xs text-slate-200 hover:bg-slate-600 disabled:opacity-50"
              >
                <XCircle className="mr-2 inline" size={14} />
                Close
              </button>
            </>
          )}

          <button
            disabled={actionLoading}
            onClick={runRootCauseInvestigation}
            className="rounded-lg bg-cyan-500 px-3 py-2 text-xs font-medium text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
          >
            {actionLoading ? (
              <Loader2 className="mr-2 inline animate-spin" size={14} />
            ) : (
              <Activity className="mr-2 inline" size={14} />
            )}
            Run root-cause analysis
          </button>

          <button
            disabled={loading}
            onClick={() => void refreshWorkspace()}
            className="rounded-lg border border-slate-700 px-3 py-2 text-xs text-slate-300 hover:bg-slate-800 disabled:opacity-50"
          >
            <RefreshCw className="mr-2 inline" size={14} />
            Refresh
          </button>
        </div>

        {actionMessage && (
          <p className="mt-4 text-sm text-emerald-400">
            {actionMessage}
          </p>
        )}

        {error && (
          <p className="mt-4 rounded-lg bg-red-500/10 p-3 text-sm text-red-400">
            {error}
          </p>
        )}

        {actionLoading && (
          <p className="mt-3 text-xs text-slate-500">
            Processing request...
          </p>
        )}

        {isClosed && (
          <p className="mt-4 text-xs text-slate-500">
            This incident is closed. No further lifecycle actions are available.
          </p>
        )}
      </div>

      {loading ? (
        <div className="rounded-xl border border-slate-800 bg-[#111c2e] py-12 text-center text-sm text-slate-400">
          <Loader2 className="mx-auto mb-3 animate-spin" />
          Loading investigation evidence...
        </div>
      ) : (
        <>
          <div className="grid gap-6 xl:grid-cols-2">
            <Panel title="Root-cause candidates" icon={<AlertTriangle size={18} />}>
              {candidates.length === 0 ? (
                <div className="py-6 text-center">
                  <p className="text-sm text-slate-300">
                    No root-cause ranking available yet.
                  </p>
                  <p className="mt-2 text-xs text-slate-500">
                    Run root-cause analysis to generate ranked candidates.
                  </p>
                </div>
              ) : (
                <div className="space-y-3">
                  {candidates
                    .slice()
                    .sort((a, b) => a.rank - b.rank)
                    .map((candidate) => (
                      <CandidateCard
                        key={candidate.id}
                        candidate={candidate}
                        services={services}
                      />
                    ))}
                </div>
              )}

              {timeline?.event_count !== undefined && (
                <p className="mt-4 text-xs text-slate-500">
                  {timeline.event_count} timeline events ·{" "}
                  {timeline.candidates.length} timeline candidates
                </p>
              )}
            </Panel>

            <Panel title="Service dependencies" icon={<GitBranch size={18} />}>
              {incidentDependencies.length === 0 ? (
                <p className="py-6 text-center text-sm text-slate-500">
                  No service dependency relationships found.
                </p>
              ) : (
                <div className="space-y-3">
                  {incidentDependencies.map((dependency) => (
                    <div
                      key={dependency.id}
                      className="flex flex-wrap items-center gap-3 rounded-lg border border-slate-800 bg-slate-900/60 p-3"
                    >
                      <span className="text-sm text-slate-200">
                        {serviceName(dependency.source_service_id)}
                      </span>
                      <ArrowRight size={16} className="text-cyan-400" />
                      <span className="text-sm text-slate-200">
                        {serviceName(dependency.target_service_id)}
                      </span>
                      <span className="ml-auto text-xs text-slate-500">
                        {dependency.dependency_type}
                      </span>
                    </div>
                  ))}
                </div>
              )}

              <p className="mt-4 text-xs leading-5 text-slate-500">
                Arrows indicate caller → dependency. A dependency relationship
                provides context; it does not prove causation.
              </p>
            </Panel>
          </div>

          <Panel title="Investigation timeline" icon={<Clock size={18} />}>
            {!timeline || timeline.events.length === 0 ? (
              <p className="py-6 text-center text-sm text-slate-500">
                No timeline events available.
              </p>
            ) : (
              <div className="space-y-0">
                {timeline.events
                  .slice()
                  .sort(
                    (a, b) =>
                      new Date(a.timestamp).getTime() -
                      new Date(b.timestamp).getTime(),
                  )
                  .map((event) => (
                    <div
                      key={event.id}
                      className="relative flex gap-4 border-l border-slate-700 pb-6 pl-5 last:border-0 last:pb-0"
                    >
                      <span className="absolute -left-[5px] top-1 h-2.5 w-2.5 rounded-full bg-cyan-400" />

                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap justify-between gap-2">
                          <button
                            onClick={() =>
                                setExpandedEventId((current) =>
                                current === event.id ? null : event.id,
                                )
                            }
                            className="text-left text-sm font-medium text-slate-200 transition hover:text-cyan-400"
                            >
                            {event.summary}
                            </button>
                          <span className="text-xs text-slate-500">
                            {formatDate(event.timestamp)}
                          </span>
                        </div>

                        <p className="mt-1 text-xs text-slate-500">
                          {event.event_type}
                          {event.service_name
                            ? ` · ${event.service_name}`
                            : ""}
                          {event.severity ? ` · ${event.severity}` : ""}
                        </p>

                        {event.source_type && (
                          <p className="mt-1 text-xs text-slate-600">
                            Source: {event.source_type}
                          </p>
                        )}
                        {expandedEventId === event.id && (
                        <div className="mt-3 rounded-lg border border-slate-800 bg-slate-950/70 p-3">
                            <p className="mb-2 text-xs font-medium text-cyan-400">
                            Event details
                            </p>

                            <pre className="overflow-x-auto whitespace-pre-wrap break-words text-xs leading-5 text-slate-400">
                            {typeof event.details === "string"
                                ? event.details
                                : JSON.stringify(event.details ?? {}, null, 2)}
                            </pre>
                        </div>
                        )}
                      </div>
                    </div>
                  ))}
              </div>
            )}

          </Panel>
            
          <Panel title="Lifecycle audit history" icon={<ShieldCheck size={18} />}>
            {history.length === 0 ? (
              <p className="py-6 text-center text-sm text-slate-500">
                No lifecycle history events available.
              </p>
            ) : (
              <div className="space-y-3">
                {history.map((event) => (
                  <div
                    key={event.id}
                    className="flex flex-wrap justify-between gap-3 border-b border-slate-800 pb-3 last:border-0"
                  >
                    <div>
                      <p className="text-sm font-medium text-slate-200">
                        {event.event_type.replaceAll("_", " ")}
                      </p>
                      {event.description && (
                        <p className="mt-1 text-xs text-slate-400">
                          {event.description}
                        </p>
                      )}
                      {event.previous_status && event.new_status && (
                        <p className="mt-1 text-xs text-slate-500">
                          {event.previous_status} → {event.new_status}
                        </p>
                      )}
                    </div>
                    <span className="text-xs text-slate-500">
                      {formatDate(event.created_at)}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </Panel>
        </>
      )}
    </div>
  );
}
