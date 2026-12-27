
import { useEffect, useState } from "react";
import {
  ArrowRight,
  GitBranch,
  Plus,
  RefreshCw,
  Server,
  Trash2,
} from "lucide-react";

import {
  dependenciesApi,
  type Service,
  type ServiceDependency,
} from "../lib/api";

interface Props {
  services: Service[];
  servicesLoading: boolean;
  servicesError: string;
}

function getApiError(error: unknown): string {
  const response = (
    error as {
      response?: {
        data?: {
          detail?: string;
        };
      };
    }
  )?.response;

  return (
    response?.data?.detail ||
    "Something went wrong. Please try again."
  );
}

export default function DependenciesPage({
  services,
  servicesLoading,
  servicesError,
}: Props) {
  const [dependencies, setDependencies] = useState<ServiceDependency[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionError, setActionError] = useState("");
  const [successMessage, setSuccessMessage] = useState("");

  const [refresh, setRefresh] = useState(0);
  const [sourceServiceId, setSourceServiceId] = useState("");
  const [targetServiceId, setTargetServiceId] = useState("");
  const [dependencyType, setDependencyType] = useState("calls");

  const [creating, setCreating] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      setLoading(true);
      setError("");

      try {
        const result = await dependenciesApi.list(500);

        if (!cancelled) {
          setDependencies(result.items);
        }
      } catch {
        if (!cancelled) {
          setError(
            "Unable to load dependencies. Check your dependencies:read permission.",
          );
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    void load();

    return () => {
      cancelled = true;
    };
  }, [refresh]);

  // Keep the selections valid when services load or change.
  useEffect(() => {
    if (services.length === 0) {
      setSourceServiceId("");
      setTargetServiceId("");
      return;
    }

    const currentSource = services.find(
      (service) => service.id === sourceServiceId,
    );

    const source =
      currentSource ?? services[0];

    if (source.id !== sourceServiceId) {
      setSourceServiceId(source.id);
    }

    const validTarget = services.find(
      (service) =>
        service.id !== source.id &&
        service.environment_id === source.environment_id &&
        service.id === targetServiceId,
    );

    if (!validTarget) {
      const nextTarget = services.find(
        (service) =>
          service.id !== source.id &&
          service.environment_id === source.environment_id,
      );

      setTargetServiceId(nextTarget?.id ?? "");
    }
  }, [services, sourceServiceId, targetServiceId]);

  const serviceById = new Map(
    services.map((service) => [service.id, service]),
  );

  const visibleDependencies = dependencies.filter(
    (dependency) =>
      serviceById.has(dependency.source_service_id) &&
      serviceById.has(dependency.target_service_id),
  );

  const selectedSource = services.find(
    (service) => service.id === sourceServiceId,
  );

  const availableTargets = services.filter(
    (service) =>
      service.id !== sourceServiceId &&
      service.environment_id === selectedSource?.environment_id,
  );

  const duplicateExists = dependencies.some(
    (dependency) =>
      dependency.environment_id === selectedSource?.environment_id &&
      dependency.source_service_id === sourceServiceId &&
      dependency.target_service_id === targetServiceId,
  );

  async function handleCreate(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();

    setActionError("");
    setSuccessMessage("");

    if (!selectedSource || !targetServiceId) {
      setActionError("Select both services before creating a relationship.");
      return;
    }

    if (sourceServiceId === targetServiceId) {
      setActionError("A service cannot depend on itself.");
      return;
    }

    if (duplicateExists) {
      setActionError("This dependency relationship already exists.");
      return;
    }

    const normalizedType = dependencyType.trim();

    if (!normalizedType) {
      setActionError("Enter a dependency type.");
      return;
    }

    if (normalizedType.length > 50) {
      setActionError("Dependency type cannot exceed 50 characters.");
      return;
    }

    setCreating(true);

    try {
      await dependenciesApi.create({
        environment_id: selectedSource.environment_id,
        source_service_id: sourceServiceId,
        target_service_id: targetServiceId,
        dependency_type: normalizedType,
      });

      setSuccessMessage("Dependency relationship created successfully.");
      setRefresh((value) => value + 1);
    } catch (err) {
      setActionError(getApiError(err));
    } finally {
      setCreating(false);
    }
  }

  async function handleDelete(dependency: ServiceDependency) {
    const sourceName =
      serviceById.get(dependency.source_service_id)?.name ?? "Source";

    const targetName =
      serviceById.get(dependency.target_service_id)?.name ?? "Target";

    const confirmed = window.confirm(
      `Remove dependency ${sourceName} → ${targetName}?`,
    );

    if (!confirmed) return;

    setActionError("");
    setSuccessMessage("");
    setDeletingId(dependency.id);

    try {
      await dependenciesApi.remove(dependency.id);

      setSuccessMessage("Dependency relationship removed successfully.");
      setRefresh((value) => value + 1);
    } catch (err) {
      setActionError(getApiError(err));
    } finally {
      setDeletingId(null);
    }
  }

  return (
    <section className="mt-6 space-y-6">
      <div className="rounded-xl border border-slate-800 bg-[#111c2e] p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2 text-cyan-400">
              <GitBranch size={18} />
              <h3 className="font-medium text-white">
                Service dependency graph
              </h3>
            </div>

            <p className="mt-2 text-xs text-slate-500">
              Configured caller-to-dependency relationships in your workspace.
            </p>
          </div>

          <button
            onClick={() => setRefresh((value) => value + 1)}
            disabled={loading}
            className="rounded-lg border border-slate-700 px-3 py-2 text-xs text-cyan-400 hover:bg-slate-800 disabled:opacity-50"
          >
            <RefreshCw size={14} className="mr-2 inline" />
            Refresh
          </button>
        </div>

        {/* Create dependency */}
        <div className="mt-6 rounded-xl border border-slate-700 bg-slate-900/50 p-4">
          <div className="mb-4 flex items-center gap-2">
            <Plus size={17} className="text-cyan-400" />
            <h4 className="text-sm font-medium text-white">
              Add service dependency
            </h4>
          </div>

          {services.length < 2 ? (
            <p className="text-sm text-slate-400">
              At least two services in the same environment are required.
            </p>
          ) : (
            <form onSubmit={handleCreate} className="space-y-4">
              <div className="grid gap-4 md:grid-cols-3">
                <div>
                  <label className="mb-2 block text-xs text-slate-400">
                    Caller service
                  </label>

                  <select
                    value={sourceServiceId}
                    onChange={(event) =>
                      setSourceServiceId(event.target.value)
                    }
                    disabled={creating || loading}
                    className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-slate-200 outline-none focus:border-cyan-500"
                  >
                    {services.map((service) => (
                      <option key={service.id} value={service.id}>
                        {service.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="mb-2 block text-xs text-slate-400">
                    Depends on
                  </label>

                  <select
                    value={targetServiceId}
                    onChange={(event) =>
                      setTargetServiceId(event.target.value)
                    }
                    disabled={
                      creating ||
                      loading ||
                      availableTargets.length === 0
                    }
                    className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-slate-200 outline-none focus:border-cyan-500"
                  >
                    {availableTargets.length === 0 ? (
                      <option value="">
                        No other service in this environment
                      </option>
                    ) : (
                      availableTargets.map((service) => (
                        <option key={service.id} value={service.id}>
                          {service.name}
                        </option>
                      ))
                    )}
                  </select>
                </div>

                <div>
                  <label className="mb-2 block text-xs text-slate-400">
                    Relationship type
                  </label>

                  <input
                    type="text"
                    value={dependencyType}
                    onChange={(event) =>
                      setDependencyType(event.target.value)
                    }
                    maxLength={50}
                    placeholder="calls"
                    disabled={creating}
                    className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-slate-200 outline-none focus:border-cyan-500"
                  />
                </div>
              </div>

              {duplicateExists && (
                <p className="text-xs text-amber-400">
                  This caller-to-dependency relationship already exists.
                </p>
              )}

              <div className="flex flex-wrap items-center justify-between gap-3">
                <p className="text-xs text-slate-500">
                  Direction: caller → dependency.
                </p>

                <button
                  type="submit"
                  disabled={
                    creating ||
                    loading ||
                    !sourceServiceId ||
                    !targetServiceId ||
                    duplicateExists ||
                    !dependencyType.trim() ||
                    availableTargets.length === 0
                  }
                  className="rounded-lg bg-cyan-500/10 px-4 py-2.5 text-xs font-medium text-cyan-400 transition hover:bg-cyan-500/20 disabled:cursor-not-allowed disabled:opacity-40"
                >
                  <Plus size={14} className="mr-2 inline" />
                  {creating ? "Creating..." : "Add dependency"}
                </button>
              </div>
            </form>
          )}
        </div>

        {actionError && (
          <p className="mt-4 rounded-lg bg-red-500/10 p-3 text-sm text-red-400">
            {actionError}
          </p>
        )}

        {successMessage && (
          <p className="mt-4 rounded-lg bg-emerald-500/10 p-3 text-sm text-emerald-400">
            {successMessage}
          </p>
        )}

        {/* Dependency overview */}
        {servicesLoading || loading ? (
          <p className="py-12 text-center text-sm text-slate-400">
            Loading service relationships...
          </p>
        ) : servicesError ? (
          <p className="mt-5 rounded-lg bg-red-500/10 p-4 text-sm text-red-400">
            {servicesError}
          </p>
        ) : error ? (
          <p className="mt-5 rounded-lg bg-red-500/10 p-4 text-sm text-red-400">
            {error}
          </p>
        ) : services.length === 0 ? (
          <p className="py-12 text-center text-sm text-slate-400">
            No services are available to display.
          </p>
        ) : (
          <>
            <div className="mt-6 grid gap-4 md:grid-cols-2">
              {services.map((service) => {
                const outgoing = visibleDependencies.filter(
                  (edge) => edge.source_service_id === service.id,
                );

                const incoming = visibleDependencies.filter(
                  (edge) => edge.target_service_id === service.id,
                );

                return (
                  <div
                    key={service.id}
                    className="rounded-xl border border-slate-700 bg-slate-900/60 p-4"
                  >
                    <div className="flex items-center gap-3">
                      <div className="rounded-lg bg-cyan-400/10 p-3 text-cyan-400">
                        <Server size={20} />
                      </div>

                      <div className="min-w-0">
                        <p className="truncate font-medium text-white">
                          {service.name}
                        </p>

                        <p className="text-xs text-slate-500">
                          {service.service_type || "Service"}
                        </p>
                      </div>
                    </div>

                    <div className="mt-4 grid grid-cols-2 gap-3">
                      <div className="rounded-lg bg-slate-800/70 p-3">
                        <p className="text-xl font-semibold text-cyan-400">
                          {outgoing.length}
                        </p>
                        <p className="text-xs text-slate-500">
                          Dependencies
                        </p>
                      </div>

                      <div className="rounded-lg bg-slate-800/70 p-3">
                        <p className="text-xl font-semibold text-slate-200">
                          {incoming.length}
                        </p>
                        <p className="text-xs text-slate-500">
                          Depended on by
                        </p>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>

            {/* Configured relationships */}
            <div className="mt-6 border-t border-slate-800 pt-5">
              <h4 className="mb-4 text-sm font-medium text-white">
                Configured relationships ({visibleDependencies.length})
              </h4>

              {visibleDependencies.length === 0 ? (
                <p className="py-8 text-center text-sm text-slate-500">
                  No dependency relationships have been configured.
                </p>
              ) : (
                <div className="space-y-3">
                  {visibleDependencies.map((edge) => (
                    <div
                      key={edge.id}
                      className="flex flex-wrap items-center gap-3 rounded-lg border border-slate-800 bg-slate-900/50 p-4"
                    >
                      <span className="font-medium text-slate-200">
                        {serviceById.get(edge.source_service_id)?.name}
                      </span>

                      <ArrowRight size={17} className="text-cyan-400" />

                      <span className="font-medium text-slate-200">
                        {serviceById.get(edge.target_service_id)?.name}
                      </span>

                      <span className="rounded-md bg-slate-800 px-2 py-1 text-xs text-slate-400">
                        {edge.dependency_type}
                      </span>

                      <button
                        onClick={() => void handleDelete(edge)}
                        disabled={deletingId !== null}
                        title="Remove dependency"
                        className="ml-auto rounded-lg p-2 text-slate-500 transition hover:bg-red-500/10 hover:text-red-400 disabled:opacity-40"
                      >
                        {deletingId === edge.id ? (
                          <RefreshCw size={15} className="animate-spin" />
                        ) : (
                          <Trash2 size={15} />
                        )}
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <p className="mt-5 text-xs leading-5 text-slate-500">
              Direction: caller → dependency. These are configured
              relationships, not proof of runtime traffic or causation.
            </p>
          </>
        )}
      </div>
    </section>
  );
}
