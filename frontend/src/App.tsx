import {
  Activity,
  AlertTriangle,
  Bell,
  ChevronDown,
  Clock3,
  Cloud,
  Database,
  GitBranch,
  LayoutDashboard,
  Search,
  Server,
  Settings,
  ShieldCheck,
  Workflow,
  Zap,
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

import HealthConnection from "./components/HealthConnection";
import AuthGate from "./components/AuthGate";

const telemetryData = [
  { time: "09:00", events: 120 },
  { time: "10:00", events: 180 },
  { time: "11:00", events: 150 },
  { time: "12:00", events: 260 },
  { time: "13:00", events: 210 },
  { time: "14:00", events: 340 },
  { time: "15:00", events: 290 },
  { time: "16:00", events: 420 },
  { time: "17:00", events: 360 },
];

const navigation = [
  { label: "Overview", icon: LayoutDashboard, active: true },
  { label: "Services", icon: Server },
  { label: "Telemetry", icon: Activity },
  { label: "Anomalies", icon: AlertTriangle },
  { label: "Incidents", icon: Workflow },
  { label: "Dependencies", icon: GitBranch },
];

const services = [
  { name: "demo-api", type: "API service", status: "Healthy", latency: "42 ms" },
  { name: "demo-database", type: "Database", status: "Degraded", latency: "286 ms" },
  { name: "demo-worker", type: "Background worker", status: "Healthy", latency: "18 ms" },
];

const incidents = [
  {
    title: "Database latency increase",
    service: "demo-database",
    severity: "High",
    time: "12 minutes ago",
  },
  {
    title: "API response time anomaly",
    service: "demo-api",
    severity: "Medium",
    time: "28 minutes ago",
  },
  {
    title: "Worker memory usage spike",
    service: "demo-worker",
    severity: "Low",
    time: "1 hour ago",
  },
];

function Sidebar() {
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

          return (
            <div
              key={item.label}
              className={`flex items-center gap-3 rounded-lg px-3 py-3 text-sm ${
                item.active
                  ? "bg-cyan-400/10 font-medium text-cyan-400"
                  : "text-slate-400"
              }`}
            >
              <Icon size={18} />
              {item.label}
            </div>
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

function StatusBadge({ status }: { status: string }) {
  const healthy = status === "Healthy";

  return (
    <span
      className={`rounded-full px-2.5 py-1 text-xs font-medium ${
        healthy
          ? "bg-emerald-400/10 text-emerald-400"
          : "bg-amber-400/10 text-amber-400"
      }`}
    >
      {status}
    </span>
  );
}

function SeverityBadge({ severity }: { severity: string }) {
  const styles: Record<string, string> = {
    High: "bg-red-400/10 text-red-400",
    Medium: "bg-amber-400/10 text-amber-400",
    Low: "bg-sky-400/10 text-sky-400",
  };

  return (
    <span className={`rounded-full px-2.5 py-1 text-xs ${styles[severity]}`}>
      {severity}
    </span>
  );
}

function Dashboard() {
  return (
    <div className="flex min-h-screen bg-[#0b1120] text-slate-200">
      <Sidebar />

      <main className="min-w-0 flex-1 px-5 py-6 md:px-8">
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
              System overview
            </h2>
            <p className="mt-1 text-sm text-slate-500">
              Monitor your services and investigate system reliability.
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

        <div className="mb-6 flex items-center justify-between">
          <div>
            <h3 className="font-medium text-white">Platform metrics</h3>
            <p className="mt-1 text-xs text-slate-500">
              Illustrative sample values — not live backend data
            </p>
          </div>
          <span className="rounded-md border border-slate-800 px-3 py-1.5 text-xs text-slate-400">
            Sample environment
          </span>
        </div>

        <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <MetricCard
            title="Services monitored"
            value="3"
            detail="Across the sample environment"
            icon={Server}
            accent="bg-cyan-400/10 text-cyan-400"
          />
          <MetricCard
            title="Active incidents"
            value="2"
            detail="Illustrative incident count"
            icon={AlertTriangle}
            accent="bg-red-400/10 text-red-400"
          />
          <MetricCard
            title="Detected anomalies"
            value="8"
            detail="Illustrative anomaly count"
            icon={Zap}
            accent="bg-amber-400/10 text-amber-400"
          />
          <MetricCard
            title="Telemetry events"
            value="12.8K"
            detail="Illustrative event volume"
            icon={Database}
            accent="bg-violet-400/10 text-violet-400"
          />
        </section>

        <section className="mt-6 grid gap-6 xl:grid-cols-3">
          <div className="rounded-xl border border-slate-800 bg-[#111c2e] p-5 xl:col-span-2">
            <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="font-medium text-white">Telemetry activity</h3>
                <p className="mt-1 text-xs text-slate-500">
                  Sample event volume over time
                </p>
              </div>
              <span className="text-xs text-slate-500">Today · Sample data</span>
            </div>

            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={telemetryData}>
                  <defs>
                    <linearGradient id="eventGradient" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#22d3ee" stopOpacity={0.3} />
                      <stop offset="95%" stopColor="#22d3ee" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid stroke="#263449" strokeDasharray="3 3" vertical={false} />
                  <XAxis
                    dataKey="time"
                    stroke="#64748b"
                    tickLine={false}
                    axisLine={false}
                    fontSize={11}
                  />
                  <YAxis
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
                    stroke="#22d3ee"
                    strokeWidth={2}
                    fill="url(#eventGradient)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="rounded-xl border border-slate-800 bg-[#111c2e] p-5">
            <div className="mb-5 flex items-center justify-between">
              <h3 className="font-medium text-white">Service health</h3>
              <span className="text-xs text-slate-500">3 services</span>
            </div>

            <div className="space-y-5">
              {services.map((service) => (
                <div
                  key={service.name}
                  className="border-b border-slate-800 pb-4 last:border-0 last:pb-0"
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <div className="rounded-md bg-slate-800 p-2 text-slate-400">
                        <Server size={16} />
                      </div>
                      <div>
                        <p className="text-sm font-medium text-slate-200">
                          {service.name}
                        </p>
                        <p className="text-xs text-slate-500">{service.type}</p>
                      </div>
                    </div>
                    <StatusBadge status={service.status} />
                  </div>
                  <p className="mt-3 text-xs text-slate-500">
                    Sample latency:{" "}
                    <span className="text-slate-300">{service.latency}</span>
                  </p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section className="mt-6 rounded-xl border border-slate-800 bg-[#111c2e] p-5">
          <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="font-medium text-white">Recent incidents</h3>
              <p className="mt-1 text-xs text-slate-500">
                Example incidents for the dashboard preview
              </p>
            </div>
            <span className="text-xs text-cyan-400">Investigation workflow preview</span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full min-w-[600px] text-left text-sm">
              <thead className="text-xs text-slate-500">
                <tr className="border-b border-slate-800">
                  <th className="pb-3 font-medium">Incident</th>
                  <th className="pb-3 font-medium">Service</th>
                  <th className="pb-3 font-medium">Severity</th>
                  <th className="pb-3 font-medium">Detected</th>
                </tr>
              </thead>
              <tbody>
                {incidents.map((incident) => (
                  <tr key={incident.title} className="border-b border-slate-800/70 last:border-0">
                    <td className="py-4 font-medium text-slate-200">
                      {incident.title}
                    </td>
                    <td className="py-4 text-slate-400">{incident.service}</td>
                    <td className="py-4">
                      <SeverityBadge severity={incident.severity} />
                    </td>
                    <td className="py-4 text-slate-500">{incident.time}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <footer className="mt-8 flex flex-wrap items-center justify-between gap-2 border-t border-slate-800 pt-5 text-xs text-slate-600">
          <span>TraceWise · Cloud Reliability Intelligence</span>
          <span className="flex items-center gap-2">
            <Clock3 size={13} />
            Dashboard preview · Sample data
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