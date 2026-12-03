import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowUpRight,
  ClipboardCheck,
  Clock,
  FileVideo,
  History,
} from "lucide-react";
import WorkspaceLayout from "../components/WorkspaceLayout";
import { apiUrl } from "../config/api";

function ReviewsAndHistory({ mode = "history" }) {
  const [analyses, setAnalyses] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState(
    mode === "reviews" ? "pending_review" : "all"
  );

  useEffect(() => {
    fetch(apiUrl("/api/analysis"))
      .then((res) => res.json())
      .then((data) => {
        if (!data.success) {
          throw new Error(data.message || "Unable to load analyses.");
        }
        setAnalyses(data.analyses || []);
      })
      .catch((err) => {
        setError(err.message || "Failed to connect to backend.");
      })
      .finally(() => setLoading(false));
  }, []);

  const filtered = analyses.filter((item) => {
    if (filter === "pending_review") {
      return (
        item.analysis_status === "completed" &&
        (!item.review_status || item.review_status === "Pending")
      );
    }
    if (filter === "reviewed") {
      return item.review_status && item.review_status !== "Pending";
    }
    return true;
  });

  return (
    <WorkspaceLayout
      title="Judge Review & History"
      breadcrumb="Workspace / Judge Review & History"
    >
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2">
          {[
            { id: "all", label: "All Analyses", icon: History },
            { id: "pending_review", label: "Awaiting Judge Review", icon: Clock },
            { id: "reviewed", label: "Judge Reviewed", icon: ClipboardCheck },
          ].map((tab) => {
            const Icon = tab.icon;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setFilter(tab.id)}
                className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-bold ${
                  filter === tab.id
                    ? "bg-[#572A2B] text-white"
                    : "border border-[#E5D7CE] bg-white text-[#572B2C]"
                }`}
              >
                <Icon size={14} />
                {tab.label}
              </button>
            );
          })}
        </div>

        <Link
          to="/upload"
          className="rounded-lg bg-[#BD4B20] px-4 py-2 text-xs font-bold text-white"
        >
          + Upload Video
        </Link>
      </div>

      {error && (
        <div className="mb-4 rounded-xl border border-red-200 bg-red-50 p-4 text-xs text-red-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="rounded-2xl border border-[#EFE5DF] bg-white p-8 text-center text-xs text-[#927B76]">
          Loading analyses from MySQL...
        </div>
      ) : filtered.length === 0 ? (
        <div className="rounded-2xl border border-[#EFE5DF] bg-white p-8 text-center text-xs text-[#927B76]">
          No analyses match this filter yet.
        </div>
      ) : (
        <div className="space-y-3">
          {filtered.map((item) => {
            const isPole = String(item.apparatus || "").toLowerCase() === "pole";
            return (
              <div
                key={item.analysis_id}
                className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-[#EFE5DF] bg-white p-4 shadow-sm"
              >
                <div className="flex items-start gap-3">
                  <div className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-orange-50 text-[#BD4B20]">
                    <FileVideo size={19} />
                  </div>
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="text-sm font-bold text-[#572B2C]">
                        {item.original_filename}
                      </p>
                      {isPole && (
                        <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-bold text-amber-800">
                          Experimental (Pole)
                        </span>
                      )}
                    </div>
                    <p className="mt-0.5 text-xs text-[#704342]">
                      {(item.apparatus || "rope").toUpperCase()} &bull;{" "}
                      {item.movement_type} &bull;{" "}
                      {item.identified_element || "Pending element analysis"}
                    </p>
                    <p className="mt-1 text-[11px] text-[#927B76]">
                      Analysis #{item.analysis_id} &bull; AI Status:{" "}
                      <strong>{item.analysis_status}</strong> &bull; Judge:{" "}
                      <strong>{item.review_status || "Pending"}</strong>
                    </p>
                  </div>
                </div>

                <Link
                  to={`/analysis/${item.analysis_id}`}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-[#BD4B20] px-4 py-2 text-xs font-bold text-white hover:bg-[#9E3C19]"
                >
                  Open Report
                  <ArrowUpRight size={14} />
                </Link>
              </div>
            );
          })}
        </div>
      )}
    </WorkspaceLayout>
  );
}

export default ReviewsAndHistory;
