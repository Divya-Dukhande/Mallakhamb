import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  ArrowUpRight,
  ClipboardCheck,
  Clock,
  Dumbbell,
  Layers,
  PlayCircle,
  ShieldCheck,
  Upload,
  Video,
} from "lucide-react";
import WorkspaceLayout from "../components/WorkspaceLayout";
import { apiUrl } from "../config/api";

const statStyles = {
  orange: { icon: "bg-orange-100 text-orange-600", line: "bg-orange-500" },
  blue: { icon: "bg-blue-100 text-blue-600", line: "bg-blue-500" },
  green: { icon: "bg-green-100 text-green-700", line: "bg-green-500" },
  amber: { icon: "bg-amber-100 text-amber-600", line: "bg-amber-500" },
};

function AthleteArt() {
  return (
    <svg
      viewBox="0 0 220 260"
      fill="none"
      className="h-full w-full"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
    >
      <circle
        cx="112"
        cy="125"
        r="91"
        stroke="#E87845"
        strokeWidth="1.5"
        strokeDasharray="4 7"
      />
      <path d="M112 15V245" stroke="#E87845" strokeWidth="5" strokeLinecap="round" />
      <circle cx="125" cy="48" r="11" fill="#E87845" />
      <path d="M119 61L96 91L60 104" stroke="#E87845" strokeWidth="11" strokeLinecap="round" />
      <path d="M119 69L151 91L184 70" stroke="#E87845" strokeWidth="11" strokeLinecap="round" />
      <path d="M96 91L115 139L155 162" stroke="#E87845" strokeWidth="12" strokeLinecap="round" />
      <path d="M96 91L68 67L43 37" stroke="#E87845" strokeWidth="11" strokeLinecap="round" />
    </svg>
  );
}

function Dashboard() {
  const [statsData, setStatsData] = useState({
    totalVideos: 0,
    aiAnalyses: 0,
    judgeReviews: 0,
    pendingReviews: 0,
  });
  const [statsLoading, setStatsLoading] = useState(true);
  const [statsError, setStatsError] = useState("");
  const [recentAnalyses, setRecentAnalyses] = useState([]);

  useEffect(() => {
    const fetchDashboardStats = async () => {
      try {
        setStatsError("");
        const [statsRes, listRes] = await Promise.all([
          fetch(apiUrl("/api/dashboard/stats")),
          fetch(apiUrl("/api/analysis")),
        ]);

        const data = await statsRes.json();
        if (!statsRes.ok || !data.success || !data.stats) {
          throw new Error(data.message || "Unable to load dashboard statistics.");
        }

        setStatsData({
          totalVideos: Number(data.stats.totalVideos) || 0,
          aiAnalyses: Number(data.stats.aiAnalyses) || 0,
          judgeReviews: Number(data.stats.judgeReviews) || 0,
          pendingReviews: Number(data.stats.pendingReviews) || 0,
        });

        if (listRes.ok) {
          const listData = await listRes.json();
          if (listData?.success && Array.isArray(listData.analyses)) {
            setRecentAnalyses(listData.analyses.slice(0, 5));
          }
        }
      } catch (error) {
        console.error("Dashboard statistics error:", error);
        setStatsError("Unable to load live statistics.");
      } finally {
        setStatsLoading(false);
      }
    };

    fetchDashboardStats();
  }, []);

  const stats = [
    {
      title: "Total Videos",
      value: statsData.totalVideos,
      description: "Videos uploaded",
      icon: Video,
      color: "orange",
    },
    {
      title: "AI Analyses",
      value: statsData.aiAnalyses,
      description: "Analyses completed",
      icon: Activity,
      color: "blue",
    },
    {
      title: "Judge Reviews",
      value: statsData.judgeReviews,
      description: "Reviews submitted",
      icon: ClipboardCheck,
      color: "green",
    },
    {
      title: "Pending Reviews",
      value: statsData.pendingReviews,
      description: "Awaiting review",
      icon: Clock,
      color: "amber",
    },
  ];

  return (
    <WorkspaceLayout title="Dashboard" breadcrumb="Workspace / Dashboard">
      {/* WELCOME SECTION */}
      <section className="relative mb-6 flex min-h-[145px] items-center overflow-hidden rounded-2xl border border-[#F0E5DC] bg-gradient-to-r from-[#FFF9F4] via-[#FFF8F2] to-[#F9EAE0] px-6 py-6 sm:px-8">
        <div className="relative z-10 max-w-[650px]">
          <p className="mb-2 text-[10px] font-extrabold tracking-[1.5px] text-[#D65D2E]">
            AI-ASSISTED PERFORMANCE SYSTEM
          </p>
          <h1 className="text-2xl font-extrabold leading-tight text-[#572B2C] sm:text-[30px]">
            Welcome to your workspace
          </h1>
          <p className="mt-2 max-w-lg text-xs leading-5 text-[#806B65] sm:text-[13px]">
            Analyze Rope Mallakhamb performances, inspect pose overlays and
            analytics, and support objective judging through explainable AI.
          </p>
        </div>

        <div className="pointer-events-none absolute right-[22%] top-0 hidden h-full w-[190px] items-center opacity-25 lg:flex">
          <AthleteArt />
        </div>
      </section>

      {/* PERFORMANCE STATISTICS */}
      <section className="mb-6">
        <div className="mb-3 flex items-center justify-between">
          <div>
            <h2 className="text-base font-extrabold text-[#572B2C]">
              Performance Overview
            </h2>
            <p className="mt-0.5 text-[11px] text-[#927B76]">
              Live summary from MySQL analysis records
            </p>
          </div>
          <span className="text-[10px] text-[#A18C84]">All time</span>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {stats.map((stat) => {
            const Icon = stat.icon;
            const style = statStyles[stat.color];
            return (
              <div
                key={stat.title}
                className="relative flex min-h-[105px] items-center gap-3 overflow-hidden rounded-xl border border-[#EFE5DF] bg-white p-4 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md"
              >
                <div
                  className={`grid h-11 w-11 shrink-0 place-items-center rounded-xl ${style.icon}`}
                >
                  <Icon size={21} />
                </div>
                <div className="min-w-0">
                  <p className="text-[11px] font-semibold text-[#806B65]">
                    {stat.title}
                  </p>
                  <h3 className="mt-0.5 text-2xl font-extrabold leading-none text-[#512A2A]">
                    {statsLoading ? "..." : stat.value}
                  </h3>
                  <p className="mt-1 text-[10px] text-[#A18C84]">
                    {stat.description}
                  </p>
                </div>
                <div className={`absolute bottom-0 left-0 h-[3px] w-full ${style.line}`} />
              </div>
            );
          })}
        </div>

        {statsError && (
          <p className="mt-3 text-xs text-red-600">
            {statsError} Please check your backend connection.
          </p>
        )}
      </section>

      {/* MAIN DASHBOARD PANELS */}
      <section className="grid grid-cols-1 gap-4 xl:grid-cols-5">
        <div className="rounded-2xl border border-[#EFE5DF] bg-white p-5 shadow-sm xl:col-span-3">
          <div className="flex items-center justify-between border-b border-[#F2EAE5] pb-4">
            <div className="flex items-center gap-2.5">
              <PlayCircle size={20} className="text-[#D65D2E]" />
              <div>
                <h2 className="text-sm font-extrabold text-[#572B2C]">
                  Start New Analysis
                </h2>
                <p className="mt-0.5 text-[10px] text-[#927B76]">
                  Upload a Rope Mallakhamb performance video (Pole: Experimental)
                </p>
              </div>
            </div>
            <Video size={19} className="text-[#D65D2E]" />
          </div>

          <div className="mt-4 flex min-h-[190px] flex-col items-center justify-center rounded-xl border border-dashed border-[#E7B18F] bg-[#FFFAF6] px-5 py-5 text-center">
            <div className="grid h-12 w-12 place-items-center rounded-full bg-[#FCE9DA] text-[#D65D2E]">
              <Upload size={22} />
            </div>
            <h3 className="mt-3 text-sm font-bold text-[#572B2C]">
              Ready to analyze a performance?
            </h3>
            <p className="mt-1 max-w-sm text-[11px] leading-5 text-[#927B76]">
              Submit a recorded performance video for AI-assisted posture, hold,
              and Code of Points observation support.
            </p>
            <Link
              to="/upload"
              className="mt-3 inline-flex items-center gap-2 rounded-lg bg-[#BD4B20] px-5 py-2.5 text-[11px] font-bold text-white shadow-sm transition hover:bg-[#9E3C19]"
            >
              Upload Video
              <ArrowUpRight size={13} />
            </Link>
          </div>
        </div>

        <div className="rounded-2xl border border-[#EFE5DF] bg-white p-5 shadow-sm xl:col-span-2">
          <div className="flex items-center justify-between border-b border-[#F2EAE5] pb-4">
            <div className="flex items-center gap-2.5">
              <Layers size={20} className="text-[#D65D2E]" />
              <div>
                <h2 className="text-sm font-extrabold text-[#572B2C]">
                  Movement Analysis
                </h2>
                <p className="mt-0.5 text-[10px] text-[#927B76]">
                  Research focus areas
                </p>
              </div>
            </div>
            <Dumbbell size={19} className="text-[#D65D2E]" />
          </div>

          <div className="mt-4 space-y-3">
            <div className="flex items-center gap-3 rounded-xl border border-[#F0E5EF] bg-[#FFFAFC] p-3">
              <div className="grid h-10 w-10 shrink-0 place-items-center rounded-lg bg-[#F0E4F5] text-purple-700">
                <ShieldCheck size={21} />
              </div>
              <div className="min-w-0 flex-1">
                <h3 className="text-xs font-bold text-[#572B2C]">Mount Analysis</h3>
                <p className="mt-1 text-[10px] leading-4 text-[#927B76]">
                  Posture, alignment, and hold observations
                </p>
              </div>
              <span className="rounded-full bg-[#F2E6F7] px-2.5 py-1 text-[9px] font-bold text-purple-700">
                Mount
              </span>
            </div>

            <div className="flex items-center gap-3 rounded-xl border border-[#E2EAF5] bg-[#F7FAFF] p-3">
              <div className="grid h-10 w-10 shrink-0 place-items-center rounded-lg bg-[#E0EDFF] text-blue-600">
                <Dumbbell size={21} />
              </div>
              <div className="min-w-0 flex-1">
                <h3 className="text-xs font-bold text-[#572B2C]">
                  Dismount Analysis
                </h3>
                <p className="mt-1 text-[10px] leading-4 text-[#927B76]">
                  Release, execution, and landing stability observations
                </p>
              </div>
              <span className="rounded-full bg-[#E3EEFF] px-2.5 py-1 text-[9px] font-bold text-blue-700">
                Dismount
              </span>
            </div>
          </div>
        </div>
      </section>

      {/* RECENT ANALYSES */}
      <section className="mt-6 rounded-2xl border border-[#EFE5DF] bg-white p-5 shadow-sm">
        <div className="flex items-center justify-between border-b border-[#F2EAE5] pb-3">
          <div>
            <h2 className="text-sm font-extrabold text-[#572B2C]">
              Recent Performance Analyses
            </h2>
            <p className="mt-0.5 text-[11px] text-[#927B76]">
              Open any completed AI report for human judge verification
            </p>
          </div>
          <Link
            to="/reviews"
            className="text-xs font-bold text-[#BD4B20] hover:underline"
          >
            View All &rarr;
          </Link>
        </div>

        {recentAnalyses.length === 0 ? (
          <p className="mt-4 text-xs text-[#927B76]">
            No videos uploaded to MySQL yet. Upload a Rope Mallakhamb video or
            explore the 8 baseline clips in Pose Visualization and Data Analytics.
          </p>
        ) : (
          <div className="mt-3 divide-y divide-[#F2EAE5]">
            {recentAnalyses.map((item) => (
              <div
                key={item.analysis_id}
                className="flex flex-wrap items-center justify-between gap-3 py-3"
              >
                <div>
                  <p className="text-xs font-bold text-[#572B2C]">
                    {item.original_filename}
                  </p>
                  <p className="mt-0.5 text-[11px] text-[#927B76]">
                    {(item.apparatus || "rope").toUpperCase()} &bull;{" "}
                    {item.movement_type} &bull;{" "}
                    {item.identified_element || item.analysis_status} &bull; Judge:{" "}
                    {item.review_status || "Pending"}
                  </p>
                </div>
                <Link
                  to={`/analysis/${item.analysis_id}`}
                  className="inline-flex items-center gap-1 rounded-lg border border-[#E5D7CE] px-3 py-1.5 text-[11px] font-bold text-[#572B2C] hover:bg-[#FFF5EE]"
                >
                  Open Report
                  <ArrowUpRight size={13} />
                </Link>
              </div>
            ))}
          </div>
        )}
      </section>
    </WorkspaceLayout>
  );
}

export default Dashboard;
