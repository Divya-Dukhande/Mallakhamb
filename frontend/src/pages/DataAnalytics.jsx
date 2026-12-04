import { useEffect, useState } from "react";
import { Info } from "lucide-react";
import {
  DonutChartCard,
  HorizontalBarChart,
} from "../components/AnalyticsCharts";
import WorkspaceLayout from "../components/WorkspaceLayout";
import { apiUrl } from "../config/api";

function DataAnalytics() {
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    fetch(apiUrl("/api/analytics/overview"))
      .then((res) => res.json())
      .then((data) => {
        if (!data.success) {
          throw new Error(data.message || "Unable to load analytics.");
        }
        setAnalytics(data);
        setError("");
      })
      .catch((err) => {
        setError(err.message || "Failed to fetch analytics.");
      })
      .finally(() => setLoading(false));
  }, []);

  const sum = analytics?.summary;

  return (
    <WorkspaceLayout
      title="Data Analytics"
      breadcrumb="Workspace / Data Analytics"
      badgeText="Real MySQL + Python Reports"
    >
      <div className="mb-6 flex items-start gap-2.5 rounded-xl border border-blue-100 bg-blue-50/70 p-4 text-xs text-blue-900">
        <Info size={16} className="mt-0.5 shrink-0" />
        <span>
          All charts reflect actual MySQL database records and verified Python
          analysis outputs. Possible AI observations are strictly separated from
          confirmed human judge decisions; Pole Mallakhamb remains labeled{" "}
          <strong>Experimental</strong>.
        </span>
      </div>

      {error && (
        <div className="mb-6 rounded-xl border border-red-200 bg-red-50 p-4 text-xs text-red-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="rounded-2xl border border-[#EFE5DF] bg-white p-10 text-center text-xs text-[#927B76]">
          Computing analytics from MySQL and Python reports...
        </div>
      ) : (
        <div className="space-y-6">
          {/* ROW 1: Mount/Dismount, Judge Confirmed vs Pending */}
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            <DonutChartCard
              title="Mount vs. Dismount Distribution"
              subtitle="Category breakdown across active records"
              data={sum?.mountVsDismount || []}
              emptyMessage="No Mount or Dismount records match the current filters."
            />

            <DonutChartCard
              title="Judge-Confirmed vs. Pending"
              subtitle="Human judge decisions vs. awaiting review"
              data={sum?.judgeReviewDistribution || []}
              emptyMessage="No judge review records match the current filters."
            />
          </div>

          {/* ROW 2: Analysis Status, Frequent Possible Faults, Confidence */}
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
            <HorizontalBarChart
              title="Video Analysis Status"
              subtitle="Pipeline execution status across records"
              data={sum?.analysisStatus || []}
              emptyMessage="No analysis status records match the current filters."
            />

            <HorizontalBarChart
              title="Frequently Observed Possible Faults"
              subtitle="Possible AI observations only (require human verification)"
              data={sum?.frequentFaults || []}
              emptyMessage="No possible execution faults flagged in the selected records."
            />

            <HorizontalBarChart
              title="Analysis Confidence Distribution"
              subtitle="Element identification confidence tiers"
              data={sum?.confidenceDistribution || []}
              emptyMessage="No identification confidence records available."
            />
          </div>

          {/* ROW 3: Posture Trends, Movement Trends */}
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            <HorizontalBarChart
              title="Posture Observation Trends"
              subtitle={`Across ${sum?.postureTrends?.reportsEvaluated ?? 0} evaluated report(s)`}
              data={sum?.postureTrends?.observationsBreakdown || []}
              emptyMessage="Insufficient posture reports for trend display."
            />

            <HorizontalBarChart
              title="Movement Control Trends"
              subtitle="Movement continuity & landing control statuses"
              data={sum?.movementTrends || []}
              emptyMessage="No movement control records available."
            />
          </div>
        </div>
      )}
    </WorkspaceLayout>
  );
}

export default DataAnalytics;
