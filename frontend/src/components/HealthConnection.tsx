import { useEffect, useState } from "react";
import { Activity, AlertCircle, LoaderCircle } from "lucide-react";
import { healthApi } from "../lib/api";

type HealthStatus = "checking" | "connected" | "disconnected";

export default function HealthConnection() {
  const [status, setStatus] = useState<HealthStatus>("checking");
  const [version, setVersion] = useState("");

  useEffect(() => {
    let active = true;

    healthApi
      .check()
      .then((data) => {
        if (!active) return;

        setStatus("connected");
        setVersion(data.version);
      })
      .catch(() => {
        if (!active) return;

        setStatus("disconnected");
      });

    return () => {
      active = false;
    };
  }, []);

  const styles = {
    checking: "text-slate-400 bg-slate-400/10",
    connected: "text-emerald-400 bg-emerald-400/10",
    disconnected: "text-red-400 bg-red-400/10",
  };

  return (
    <div
      className={`flex items-center gap-2 rounded-lg px-3 py-2 text-xs ${styles[status]}`}
    >
      {status === "checking" && (
        <LoaderCircle size={14} className="animate-spin" />
      )}

      {status === "connected" && <Activity size={14} />}

      {status === "disconnected" && <AlertCircle size={14} />}

      <span>
        {status === "checking" && "Connecting to API..."}
        {status === "connected" && `API Connected · v${version}`}
        {status === "disconnected" && "API Disconnected"}
      </span>
    </div>
  );
}
