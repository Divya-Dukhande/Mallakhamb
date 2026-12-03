import { useEffect, useState } from "react";
import { Filter, FlaskConical, Info } from "lucide-react";
import {
  DonutChartCard,
  EmptyChartState,
  HorizontalBarChart,
} from "../components/AnalyticsCharts";
import WorkspaceLayout from "../components/WorkspaceLayout";
import { apiUrl } from "../config/api";

function DataAnalytics() {
  const [source, setSource] = useState("combined");
  const [apparatus, setApparatus] = useState("all");
  const [category, setCategory] = useState("all");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");

  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const qs = new URLSearchParams({
      source,
      apparatus,
      category,
      ...(startDate ? { startDate } : {}),
      ...(endDate ? { endDate } : {}),
    });

    fetch(apiUrl(`/api/analytics/overview?${qs.toString()}`))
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
  }, [source, apparatus, category, startDate, endDate]);

  const sum = analytics?.summary;
  const ropeSum = analytics?.byApparatus?.rope?.summary;
  const poleSum = analytics?.byApparatus?.pole?.summary;
  const dsDist = analytics?.datasetClassDistribution;

  return (
    <WorkspaceLayout
      title="Data Analytics"
      breadcrumb="Workspace / Data Analytics"
      badgeText="Real MySQL + Python Reports"
    >
      {/* FILTERS */}
      <section className="mb-6 rounded-2xl border border-[#EFE5DF] bg-white p-5 shadow-sm">
        <div className="mb-4 flex items-center gap-2 text-[#572B2C]">
          <Filter size={16} className="text-[#BD4B20]" />
          <h3 className="text-sm font-extrabold">Analytics Filters</h3>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div>
            <label className="block text-[11px] font-bold text-[#572B2C]">
              Data Source
            </label>
            <select
              value={source}
              onChange={(e) => setSource(e.target.value)}
              className="mt-1 w-full rounded-xl border border-[#E5D7CE] bg-white px-3 py-2 text-xs font-semibold"
            >
              <option value="combined">Combined (MySQL + Rope Dataset)</option>
              <option value="mysql">MySQL Uploaded Analyses Only</option>
              <option value="dataset">Rope Dataset Baseline (8 Videos)</option>
            </select>
          </div>

          <div>
            <label className="block text-[11px] font-bold text-[#572B2C]">
              Apparatus
            </label>
            <select
              value={apparatus}
              onChange={(e) => setApparatus(e.target.value)}
              className="mt-1 w-full rounded-xl border border-[#E5D7CE] bg-white px-3 py-2 text-xs font-semibold"
            >
              <option value="all">All Apparatus</option>
              <option value="rope">Rope (Tested)</option>
              <option value="pole">Pole (Experimental)</option>
            </select>
          </div>

          <div>
            <label className="block text-[11px] font-bold text-[#572B2C]">
              Movement Category
            </label>
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="mt-1 w-full rounded-xl border border-[#E5D7CE] bg-white px-3 py-2 text-xs font-semibold"
            >
              <option value="all">All Categories</option>
              <option value="mount">Mount</option>
              <option value="dismount">Dismount</option>
            </select>
          </div>

          <div>
            <label className="block text-[11px] font-bold text-[#572B2C]">
              Start Date (Uploads)
            </label>
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="mt-1 w-full rounded-xl border border-[#E5D7CE] bg-white px-3 py-2 text-xs"
            />
          </div>

          <div>
            <label className="block text-[11px] font-bold text-[#572B2C]">
              End Date (Uploads)
            </label>
            <input
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="mt-1 w-full rounded-xl border border-[#E5D7CE] bg-white px-3 py-2 text-xs"
            />
          </div>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-3 text-xs text-[#704342]">
          <span className="rounded-lg bg-[#FAF7F3] px-3 py-1.5 font-semibold">
            MySQL Uploaded Records: {analytics?.counts?.mysqlUploadedAnalyses ?? 0}
          </span>
          <span className="rounded-lg bg-[#FAF7F3] px-3 py-1.5 font-semibold">
            Rope Dataset Reports: {analytics?.counts?.datasetBaselineReports ?? 0}
          </span>
          <span className="rounded-lg bg-orange-50 px-3 py-1.5 font-bold text-[#BD4B20]">
            Active Filtered Total: {analytics?.counts?.combinedFilteredRecords ?? 0}
          </span>
        </div>
      </section>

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
          {/* ROW 1: Mount/Dismount, Rope/Pole, Judge Confirmed vs Pending */}
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
            <DonutChartCard
              title="Mount vs. Dismount Distribution"
              subtitle="Category breakdown across active records"
              data={sum?.mountVsDismount || []}
              emptyMessage="No Mount or Dismount records match the current filters."
            />

            <DonutChartCard
              title="Rope vs. Pole Distribution"
              subtitle="Pole remains Experimental until validated"
              data={sum?.ropeVsPole || []}
              emptyMessage="No Rope or Pole records match the current filters."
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

          {/* ROW 3: Posture Trends, Movement Trends, Hold Stability Trends */}
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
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

            <HorizontalBarChart
              title="Hold Stability Trends"
              subtitle="Mid-skill hold vs. continuous motion vs. pre-skill stillness"
              data={sum?.holdStabilityTrends || []}
              emptyMessage="No hold stability records available."
            />
          </div>

          {/* ROW 4: Dataset Class Distribution & Separate Rope vs Pole Comparison */}
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            <HorizontalBarChart
              title="Dataset Class Distribution (Rope Inventory)"
              subtitle={`Active Rope inventory (${dsDist?.ropeActiveTotal ?? 0} clips)`}
              data={dsDist?.ropeActiveClasses || []}
              emptyMessage="No Rope dataset classes match the selected filters."
            />

            <div className="rounded-2xl border border-[#EFE5DF] bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-sm font-extrabold text-[#572B2C]">
                  Separate Apparatus Summary: Rope vs. Pole
                </h3>
                <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-0.5 text-[10px] font-bold text-amber-800">
                  <FlaskConical size={11} />
                  Pole: Experimental
                </span>
              </div>
              <p className="mt-0.5 text-[11px] text-[#927B76]">
                Kept separate so unvalidated Pole clips never skew Rope metrics.
              </p>

              <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div className="rounded-xl border border-green-200 bg-green-50/50 p-4">
                  <p className="text-xs font-extrabold text-green-900">
                    Rope Mallakhamb (Tested)
                  </p>
                  <p className="mt-2 text-xs text-green-900">
                    Analyzed Records: <strong>{ropeSum?.totalRecords ?? 0}</strong>
                  </p>
                  <p className="mt-1 text-xs text-green-800">
                    Possible Fault Types:{" "}
                    <strong>{ropeSum?.frequentFaults?.length ?? 0}</strong>
                  </p>
                </div>

                <div className="rounded-xl border border-amber-200 bg-amber-50/50 p-4">
                  <p className="text-xs font-extrabold text-amber-950">
                    Pole Mallakhamb (Experimental)
                  </p>
                  <p className="mt-2 text-xs text-amber-900">
                    Analyzed Uploads:{" "}
                    <strong>{poleSum?.totalRecords ?? 0}</strong>
                  </p>
                  <p className="mt-1 text-xs text-amber-800">
                    Unprocessed Reference Clips:{" "}
                    <strong>
                      {dsDist?.poleRawUnprocessed?.total ?? 0}
                    </strong>{" "}
                    ({dsDist?.poleRawUnprocessed?.mounts ?? 0} mounts,{" "}
                    {dsDist?.poleRawUnprocessed?.dismounts ?? 0} dismounts)
                  </p>
                </div>
              </div>

              {(poleSum?.totalRecords ?? 0) === 0 && (
                <div className="mt-4">
                  <EmptyChartState message="No Pole Mallakhamb videos have been analyzed yet. Pole comparison metrics are withheld until real Pole analyses exist." />
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </WorkspaceLayout>
  );
}

export default DataAnalytics;
