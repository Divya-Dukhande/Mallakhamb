import { useEffect, useState } from "react";
import { BookOpen, FlaskConical, ShieldCheck } from "lucide-react";
import WorkspaceLayout from "../components/WorkspaceLayout";
import { apiUrl } from "../config/api";

function ResearchInsights() {
  const [data, setData] = useState(null);
  const [selectedGraphVid, setSelectedGraphVid] = useState("M01");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    fetch(apiUrl("/api/analytics/research-insights"))
      .then((res) => res.json())
      .then((payload) => {
        if (!payload.success) {
          throw new Error(payload.message || "Unable to load research insights.");
        }
        setData(payload);
        const vids = Object.keys(payload.graphsByVideo || {}).sort();
        if (vids.length > 0 && !vids.includes("M01")) {
          setSelectedGraphVid(vids[0]);
        }
      })
      .catch((err) => {
        setError(err.message || "Failed to load dataset insights.");
      })
      .finally(() => setLoading(false));
  }, []);

  const cop = data?.copReferenceSummary;
  const metrics = data?.researchMetrics || [];
  const graphVids = Object.keys(data?.graphsByVideo || {}).sort();
  const activeGraphs = (data?.graphsByVideo || {})[selectedGraphVid] || [];

  return (
    <WorkspaceLayout
      title="Dataset & Research Insights"
      breadcrumb="Workspace / Dataset & Research Insights"
      badgeText="MCA Technical Research"
    >
      {error && (
        <div className="mb-5 rounded-xl border border-red-200 bg-red-50 p-4 text-xs text-red-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="rounded-2xl border border-[#EFE5DF] bg-white p-10 text-center text-xs text-[#927B76]">
          Loading research dataset and evaluation metrics...
        </div>
      ) : (
        <div className="space-y-6">
          {/* SCOPE & CODE OF POINTS SUMMARY */}
          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            <div className="rounded-2xl border border-[#EFE5DF] bg-white p-5 shadow-sm">
              <div className="flex items-center gap-2 text-[#572B2C]">
                <ShieldCheck size={18} className="text-green-700" />
                <h3 className="text-sm font-extrabold">
                  Active Rope Dataset (Tested)
                </h3>
              </div>
              <p className="mt-2 text-2xl font-extrabold text-[#572B2C]">
                {data?.inventory?.length || 0} Videos
              </p>
              <p className="mt-1 text-xs text-[#704342]">
                3 Mounts + 5 Dismounts from{" "}
                <code>ai_module/data/rope/video_inventory.csv</code>
              </p>
            </div>

            <div className="rounded-2xl border border-[#EFE5DF] bg-white p-5 shadow-sm">
              <div className="flex items-center gap-2 text-[#572B2C]">
                <BookOpen size={18} className="text-[#BD4B20]" />
                <h3 className="text-sm font-extrabold">
                  {cop?.document} ({cop?.edition})
                </h3>
              </div>
              <p className="mt-2 text-xs leading-6 text-[#422522]">
                Rope: <strong>{cop?.ropeMounts}</strong> Mounts,{" "}
                <strong>{cop?.ropeDismounts}</strong> Dismounts
                <br />
                Pole: <strong>{cop?.poleMounts}</strong> Mounts,{" "}
                <strong>{cop?.poleDismounts}</strong> Dismounts
                <br />
                Rules: <strong>{cop?.executionCriteriaCount}</strong> criteria,{" "}
                <strong>{cop?.minorDeductionRulesCount}</strong> minor deductions
              </p>
            </div>

            <div className="rounded-2xl border border-amber-200 bg-amber-50/50 p-5 shadow-sm">
              <div className="flex items-center gap-2 text-amber-950">
                <FlaskConical size={18} />
                <h3 className="text-sm font-extrabold">Research Policy</h3>
              </div>
              <p className="mt-2 text-xs leading-5 text-amber-900">
                {data?.researchBoundaryNote}
              </p>
            </div>
          </div>

          {/* TECHNICAL METRICS TABLE (RERUN EVALUATION) */}
          <div className="rounded-2xl border border-[#EFE5DF] bg-white p-5 shadow-sm">
            <h3 className="text-sm font-extrabold text-[#572B2C]">
              Verified Technical Evaluation Across 8 Rope Videos
            </h3>
            <p className="mt-0.5 text-xs text-[#927B76]">
              Loaded directly from{" "}
              <code>
                ai_module/outputs/rope/rerun_evaluation/research_evaluation/research_summary.json
              </code>
            </p>

            <div className="mt-4 overflow-x-auto">
              <table className="w-full min-w-[780px] text-left text-xs">
                <thead>
                  <tr className="border-b border-[#EDE3DC] text-[11px] uppercase text-[#927B76]">
                    <th className="py-2 pr-3">ID</th>
                    <th className="py-2 pr-3">Action</th>
                    <th className="py-2 pr-3">FPS</th>
                    <th className="py-2 pr-3">Coverage</th>
                    <th className="py-2 pr-3">Mean Vis.</th>
                    <th className="py-2 pr-3">Quality Tier</th>
                    <th className="py-2 pr-3">Hold Status</th>
                    <th className="py-2 pr-3">Faults</th>
                    <th className="py-2">Identified Element</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#F4EBE5]">
                  {metrics.map((m) => (
                    <tr key={m.video_id}>
                      <td className="py-2.5 pr-3 font-extrabold text-[#572B2C]">
                        {m.video_id}
                      </td>
                      <td className="py-2.5 pr-3 capitalize">{m.action}</td>
                      <td className="py-2.5 pr-3">{m.fps}</td>
                      <td className="py-2.5 pr-3">
                        {Math.round((m.detection_coverage_ratio || 0) * 100)}%
                      </td>
                      <td className="py-2.5 pr-3">
                        {m.mean_landmark_visibility}
                      </td>
                      <td className="py-2.5 pr-3 capitalize">{m.quality_tier}</td>
                      <td className="py-2.5 pr-3">
                        {m.hold_stability_module_status}
                      </td>
                      <td className="py-2.5 pr-3 font-bold">
                        {m.possible_faults_flagged}
                      </td>
                      <td className="py-2.5">
                        {m.identified_element} ({m.identification_confidence})
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* DIAGNOSTIC POSTURE GRAPHS (TECHNICAL ONLY) */}
          <div className="rounded-2xl border border-[#EFE5DF] bg-white p-5 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-sm font-extrabold text-[#572B2C]">
                  Technical Posture Graphs (Joint Angles &amp; Alignment)
                </h3>
                <p className="mt-0.5 text-xs text-[#927B76]">
                  Pre-generated matplotlib plots kept here for research viva,
                  separate from the judge report.
                </p>
              </div>

              <select
                value={selectedGraphVid}
                onChange={(e) => setSelectedGraphVid(e.target.value)}
                className="rounded-xl border border-[#E5D7CE] bg-white px-3 py-2 text-xs font-bold"
              >
                {graphVids.map((vid) => (
                  <option key={vid} value={vid}>
                    Video {vid}
                  </option>
                ))}
              </select>
            </div>

            {activeGraphs.length === 0 ? (
              <p className="mt-4 text-xs text-[#927B76]">
                No posture graphs found for this video.
              </p>
            ) : (
              <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
                {activeGraphs.map((g) => (
                  <div
                    key={g.url}
                    className="rounded-xl border border-[#EFE5DF] bg-[#FFFAF6] p-3"
                  >
                    <p className="mb-2 text-xs font-bold capitalize text-[#572B2C]">
                      {g.name}
                    </p>
                    <img
                      src={apiUrl(g.url)}
                      alt={`${selectedGraphVid} ${g.name}`}
                      className="w-full rounded-lg border border-[#EDE3DC] bg-white"
                    />
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* POLE EXPERIMENTAL DATASET & LIVE MYSQL APPARATUS SUMMARY */}
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            <div className="rounded-2xl border border-amber-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-sm font-extrabold text-[#572B2C]">
                  Pole Mallakhamb Reference Clips
                </h3>
                <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-0.5 text-[10px] font-bold text-amber-800">
                  <FlaskConical size={11} />
                  Experimental
                </span>
              </div>
              <p className="mt-1 text-xs text-[#704342]">
                {data?.poleDatasetSummary?.totalClips ?? 0} raw reference clips
                in <code>ai_module/data/pole/</code> (
                {data?.poleDatasetSummary?.mountsCount ?? 0} mounts,{" "}
                {data?.poleDatasetSummary?.dismountsCount ?? 0} dismounts)
                preserved unprocessed as unvalidated Pole baseline material.
              </p>

              {(data?.poleDatasetSummary?.clips || []).length > 0 && (
                <div className="mt-3 max-h-56 overflow-y-auto rounded-xl border border-[#EFE5DF]">
                  <table className="w-full text-left text-xs">
                    <thead className="sticky top-0 bg-[#FAF7F3] text-[10px] uppercase text-[#927B76]">
                      <tr>
                        <th className="px-3 py-2">Clip Filename</th>
                        <th className="px-3 py-2">Category</th>
                        <th className="px-3 py-2">Size</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#F4EBE5]">
                      {data.poleDatasetSummary.clips.map((c) => (
                        <tr key={`${c.category}-${c.filename}`}>
                          <td className="px-3 py-2 font-medium text-[#422522]">
                            {c.filename}
                          </td>
                          <td className="px-3 py-2">{c.category}</td>
                          <td className="px-3 py-2">{c.size_mb} MB</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div className="rounded-2xl border border-[#EFE5DF] bg-white p-5 shadow-sm">
              <h3 className="text-sm font-extrabold text-[#572B2C]">
                Live MySQL Uploaded Analyses Breakdown
              </h3>
              <p className="mt-1 text-xs text-[#704342]">
                Direct grouped counts from MySQL <code>videos</code> and{" "}
                <code>analyses</code> tables.
              </p>

              {(data?.mysqlApparatusBreakdown || []).length === 0 ? (
                <p className="mt-4 text-xs text-[#927B76]">
                  No uploaded analyses recorded in MySQL yet.
                </p>
              ) : (
                <div className="mt-3 overflow-x-auto rounded-xl border border-[#EFE5DF]">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-[#FAF7F3] text-[10px] uppercase text-[#927B76]">
                      <tr>
                        <th className="px-3 py-2">Apparatus</th>
                        <th className="px-3 py-2">Requested Type</th>
                        <th className="px-3 py-2">Status</th>
                        <th className="px-3 py-2">Records</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#F4EBE5]">
                      {data.mysqlApparatusBreakdown.map((row, idx) => (
                        <tr key={idx}>
                          <td className="px-3 py-2 font-bold capitalize text-[#572B2C]">
                            {row.apparatus || "rope"}
                            {String(row.apparatus).toLowerCase() === "pole"
                              ? " (Experimental)"
                              : ""}
                          </td>
                          <td className="px-3 py-2 capitalize">
                            {row.movement_type}
                          </td>
                          <td className="px-3 py-2 capitalize">
                            {row.analysis_status || "unknown"}
                          </td>
                          <td className="px-3 py-2 font-bold">{row.count}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </WorkspaceLayout>
  );
}

export default ResearchInsights;
