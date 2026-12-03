import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeft,
  Award,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  Eye,
  Flag,
  HelpCircle,
  Loader2,
  Play,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { apiUrl } from "../config/api";

const STATUS_BADGES = {
  ready_for_routine_review: {
    label: "Ready for Routine Review",
    cls: "bg-green-100 text-green-800 border-green-200",
  },
  closer_judge_review_recommended: {
    label: "Closer Judge Review Recommended",
    cls: "bg-amber-100 text-amber-800 border-amber-200",
  },
  limited_video_evidence: {
    label: "Limited Video Evidence",
    cls: "bg-red-100 text-red-800 border-red-200",
  },
  processing_failed: {
    label: "Processing Failed",
    cls: "bg-red-100 text-red-800 border-red-200",
  },
};

const CONFIDENCE_LABELS = {
  declared_supported: "Declared Skill Supported by Video",
  declared_unconfirmed: "Declared Skill Needs Direct Judge Check",
  moderate_evidence: "Moderate Visual Evidence (Judge to Confirm)",
  low_tentative: "Tentative Suggestion (Judge to Confirm)",
  unable_to_identify: "Unable to Identify Confidently",
};

function AnalysisReport() {
  const { id } = useParams();
  const videoRef = useRef(null);

  const [analysis, setAnalysis] = useState(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [playbackRate, setPlaybackRate] = useState(1);

  const [copElements, setCopElements] = useState([]);
  const [reviewStatus, setReviewStatus] = useState("Pending");
  const [confirmedElement, setConfirmedElement] = useState("");
  const [judgeComments, setJudgeComments] = useState("");
  const [savingReview, setSavingReview] = useState(false);
  const [saveMessage, setSaveMessage] = useState("");
  const [saveError, setSaveError] = useState("");

  useEffect(() => {
    fetch(apiUrl("/api/cop-elements"))
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (data?.success && data.apparatus) {
          const all = [
            ...(data.apparatus.rope?.mounts || []),
            ...(data.apparatus.rope?.dismounts || []),
            ...(data.apparatus.pole?.mounts || []),
            ...(data.apparatus.pole?.dismounts || []),
          ];
          setCopElements(all);
        }
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    let active = true;
    let timer = null;

    const load = async () => {
      try {
        const res = await fetch(apiUrl(`/api/analysis/${id}`));
        const data = await res.json();
        if (!active) return;

        if (!res.ok || !data.success) {
          throw new Error(data.message || "Unable to load analysis.");
        }

        const item = data.analysis;
        setAnalysis(item);
        setLoadError("");

        if (item.review) {
          setReviewStatus(item.review.status || "Pending");
          setConfirmedElement(item.review.confirmed_element || "");
          setJudgeComments(item.review.judge_comments || "");
        }

        if (
          item.analysis_status === "pending" ||
          item.analysis_status === "processing"
        ) {
          timer = setTimeout(load, 2000);
        }
      } catch (err) {
        if (active) {
          setLoadError(err.message || "Failed to fetch analysis report.");
        }
      } finally {
        if (active) setLoading(false);
      }
    };

    load();
    return () => {
      active = false;
      if (timer) clearTimeout(timer);
    };
  }, [id]);

  const seekTo = (seconds) => {
    const el = videoRef.current;
    if (!el || !Number.isFinite(Number(seconds))) return;
    el.currentTime = Math.max(0, Number(seconds));
    el.play().catch(() => {});
    el.scrollIntoView({ behavior: "smooth", block: "center" });
  };

  const changeSpeed = (rate) => {
    setPlaybackRate(rate);
    if (videoRef.current) {
      videoRef.current.playbackRate = rate;
    }
  };

  const handleSaveReview = async (e) => {
    e.preventDefault();
    setSavingReview(true);
    setSaveMessage("");
    setSaveError("");

    try {
      const res = await fetch(apiUrl(`/api/analysis/${id}/review`), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          status: reviewStatus,
          confirmed_element: confirmedElement.trim() || null,
          judge_comments: judgeComments.trim() || null,
        }),
      });
      const data = await res.json();
      if (!res.ok || !data.success) {
        throw new Error(data.message || "Could not save judge review.");
      }
      setSaveMessage("Judge decision saved to database.");
    } catch (err) {
      setSaveError(err.message || "Failed to save judge decision.");
    } finally {
      setSavingReview(false);
    }
  };

  if (loading) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-[#FAF7F3] px-4 text-[#422522]">
        <Loader2 size={32} className="animate-spin text-[#BD4B20]" />
        <p className="mt-3 text-sm font-semibold">Loading performance report...</p>
      </div>
    );
  }

  if (loadError || !analysis) {
    return (
      <div className="min-h-screen bg-[#FAF7F3] px-5 py-12 text-[#422522]">
        <div className="mx-auto max-w-xl rounded-2xl border border-red-200 bg-white p-6 text-center shadow-sm">
          <AlertTriangle size={32} className="mx-auto text-red-600" />
          <h2 className="mt-3 text-lg font-extrabold text-[#572B2C]">
            Unable to Load Report
          </h2>
          <p className="mt-2 text-sm text-red-700">
            {loadError || "Analysis record not found."}
          </p>
          <Link
            to="/"
            className="mt-5 inline-flex items-center gap-2 rounded-lg bg-[#BD4B20] px-4 py-2.5 text-xs font-bold text-white"
          >
            <ArrowLeft size={14} />
            Back to Dashboard
          </Link>
        </div>
      </div>
    );
  }

  if (
    analysis.analysis_status === "pending" ||
    analysis.analysis_status === "processing"
  ) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-[#FAF7F3] px-4 text-[#422522]">
        <div className="max-w-md rounded-2xl border border-[#EFE5DF] bg-white p-8 text-center shadow-sm">
          <Loader2 size={36} className="mx-auto animate-spin text-[#BD4B20]" />
          <h2 className="mt-4 text-lg font-extrabold text-[#572B2C]">
            Analyzing Performance Video
          </h2>
          <p className="mt-2 text-xs leading-5 text-[#927B76]">
            {analysis.original_filename} is being processed by the Python AI
            module. This page refreshes automatically when the judge report is
            ready.
          </p>
        </div>
      </div>
    );
  }

  if (analysis.analysis_status === "failed" || !analysis.report) {
    return (
      <div className="min-h-screen bg-[#FAF7F3] px-5 py-12 text-[#422522]">
        <div className="mx-auto max-w-xl rounded-2xl border border-red-200 bg-white p-6 shadow-sm">
          <div className="flex items-center gap-3 text-red-700">
            <ShieldAlert size={26} />
            <h2 className="text-lg font-extrabold">AI Analysis Failed</h2>
          </div>
          <p className="mt-3 text-sm text-[#422522]">
            {analysis.error_message ||
              "The uploaded video could not be processed."}
          </p>
          <div className="mt-6 flex gap-3">
            <Link
              to="/upload"
              className="rounded-lg bg-[#BD4B20] px-4 py-2.5 text-xs font-bold text-white"
            >
              Upload Another Video
            </Link>
            <Link
              to="/"
              className="rounded-lg border border-[#E5D7CE] px-4 py-2.5 text-xs font-semibold text-[#572B2C]"
            >
              Dashboard
            </Link>
          </div>
        </div>
      </div>
    );
  }

  const report = analysis.report;
  const jr = report.judge_report;
  const secA = jr.A_performance_overview;
  const secB = jr.B_element_identification;
  const secC = jr.C_what_went_well || [];
  const secD = jr.D_body_position_and_alignment;
  const secE = jr.E_movement_control_and_balance;
  const secF = jr.F_hold_analysis;
  const secG = jr.G_possible_execution_faults || [];
  const secH = jr.H_completion_and_landing;
  const secI = jr.I_video_quality_and_limitations;
  const secJ = jr.J_overall_performance_summary;
  const timestamps = report.timestamps || [];

  const statusMeta =
    STATUS_BADGES[report.overall_assessment_status] ||
    STATUS_BADGES.closer_judge_review_recommended;
  const isPole = String(secA.apparatus || "").toLowerCase() === "pole";

  return (
    <div className="min-h-screen bg-[#FAF7F3] text-[#422522]">
      {/* TOP BAR */}
      <header className="border-b border-[#EDE3DC] bg-white">
        <div className="mx-auto flex max-w-[1380px] flex-wrap items-center justify-between gap-3 px-5 py-4 sm:px-8">
          <div className="flex items-center gap-3">
            <div className="grid h-10 w-10 place-items-center rounded-xl bg-[#F47B42] text-xl font-extrabold text-white">
              M
            </div>
            <div>
              <h1 className="text-sm font-extrabold text-[#572A2B]">
                Mallakhamb Judge Performance Review
              </h1>
              <p className="text-[11px] text-[#927B76]">
                Decision-Support Only &bull; Human Judges Hold Final Authority
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Link
              to="/history"
              className="rounded-lg border border-[#EFE5DF] px-3 py-2 text-xs font-semibold text-[#704342] hover:bg-[#FFF5EE]"
            >
              History
            </Link>
            <Link
              to="/upload"
              className="rounded-lg border border-[#EFE5DF] px-3 py-2 text-xs font-semibold text-[#704342] hover:bg-[#FFF5EE]"
            >
              + New Upload
            </Link>
            <Link
              to="/"
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#572A2B] px-3 py-2 text-xs font-semibold text-white"
            >
              <ArrowLeft size={14} />
              Dashboard
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-[1380px] space-y-6 px-5 py-7 sm:px-8">
        {/* HUMAN AUTHORITY BANNER */}
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-amber-200 bg-amber-50/90 px-5 py-4">
          <div className="flex items-start gap-3">
            <ShieldCheck size={20} className="mt-0.5 shrink-0 text-amber-800" />
            <div>
              <p className="text-sm font-extrabold text-amber-950">
                Human Judge Verification Required
              </p>
              <p className="mt-0.5 text-xs text-amber-900">
                AI observations below assist your review and never replace
                human judging or assign official scores/deductions.
              </p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {isPole && (
              <span className="rounded-full border border-amber-300 bg-white px-3 py-1 text-xs font-bold text-amber-800">
                Pole Mallakhamb (Experimental)
              </span>
            )}
            <span
              className={`rounded-full border px-3 py-1 text-xs font-bold ${statusMeta.cls}`}
            >
              {statusMeta.label}
            </span>
          </div>
        </div>

        {/* SECTION A: PERFORMANCE OVERVIEW */}
        <section className="rounded-2xl border border-[#EFE5DF] bg-white p-5 shadow-sm sm:p-6">
          <h2 className="text-sm font-extrabold uppercase tracking-wide text-[#572B2C]">
            A. Performance Overview
          </h2>
          <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
            <div className="rounded-xl border border-[#F2EAE5] bg-[#FFFAF6] p-3">
              <p className="text-[10px] font-bold uppercase text-[#927B76]">
                Video File
              </p>
              <p className="mt-1 truncate text-xs font-bold text-[#572B2C]">
                {secA.video_name}
              </p>
            </div>
            <div className="rounded-xl border border-[#F2EAE5] bg-[#FFFAF6] p-3">
              <p className="text-[10px] font-bold uppercase text-[#927B76]">
                Apparatus
              </p>
              <p className="mt-1 text-xs font-bold text-[#572B2C]">
                {secA.apparatus} {isPole ? "(Experimental)" : "(Tested)"}
              </p>
            </div>
            <div className="rounded-xl border border-[#F2EAE5] bg-[#FFFAF6] p-3">
              <p className="text-[10px] font-bold uppercase text-[#927B76]">
                Category
              </p>
              <p className="mt-1 text-xs font-bold text-[#572B2C]">
                {secA.category}
              </p>
            </div>
            <div className="rounded-xl border border-[#F2EAE5] bg-[#FFFAF6] p-3">
              <p className="text-[10px] font-bold uppercase text-[#927B76]">
                Duration
              </p>
              <p className="mt-1 text-xs font-bold text-[#572B2C]">
                {secA.duration_label}
              </p>
            </div>
            <div className="col-span-2 rounded-xl border border-[#F2EAE5] bg-[#FFFAF6] p-3">
              <p className="text-[10px] font-bold uppercase text-[#927B76]">
                Identified Element
              </p>
              <p className="mt-1 text-xs font-extrabold text-[#BD4B20]">
                {secA.identified_element}
              </p>
              <p className="mt-0.5 text-[11px] text-[#704342]">
                {CONFIDENCE_LABELS[secA.identification_confidence] ||
                  secA.identification_confidence}
              </p>
            </div>
          </div>
        </section>

        {/* VIDEO PLAYER + TIMELINE MOMENTS */}
        <section className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="rounded-2xl border border-[#EFE5DF] bg-white p-5 shadow-sm lg:col-span-6">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-sm font-extrabold text-[#572B2C]">
                Performance Video Playback
              </h2>
              <div className="flex items-center gap-1.5">
                {[0.25, 0.5, 1].map((rate) => (
                  <button
                    key={rate}
                    type="button"
                    onClick={() => changeSpeed(rate)}
                    className={`rounded-md px-2.5 py-1 text-xs font-bold ${
                      playbackRate === rate
                        ? "bg-[#572A2B] text-white"
                        : "border border-[#E5D7CE] bg-[#FAF7F3] text-[#572A2B]"
                    }`}
                  >
                    {rate}x
                  </button>
                ))}
              </div>
            </div>

            {analysis.video_url ? (
              <div className="overflow-hidden rounded-xl bg-black">
                <video
                  ref={videoRef}
                  src={apiUrl(analysis.video_url)}
                  controls
                  playsInline
                  className="max-h-[460px] w-full object-contain"
                />
              </div>
            ) : (
              <div className="rounded-xl bg-[#FAF7F3] p-8 text-center text-xs text-[#927B76]">
                Video playback unavailable.
              </div>
            )}
          </div>

          <div className="rounded-2xl border border-[#EFE5DF] bg-white p-5 shadow-sm lg:col-span-6">
            <h2 className="text-sm font-extrabold text-[#572B2C]">
              Key Timestamped Moments
            </h2>
            <p className="mt-1 text-xs text-[#927B76]">
              Click any moment to jump directly to that timestamp in the video
            </p>
            <div className="mt-4 max-h-[420px] space-y-2.5 overflow-y-auto pr-1">
              {timestamps.map((m, idx) => (
                <button
                  key={`${m.key}-${idx}`}
                  type="button"
                  onClick={() => seekTo(m.timestamp_seconds)}
                  className="flex w-full items-start gap-3 rounded-xl border border-[#EFE5DF] bg-[#FFFAF6] p-3 text-left transition hover:border-[#D65D2E] hover:bg-[#FFF5EE]"
                >
                  <span
                    className={`shrink-0 rounded-lg px-2.5 py-1 text-xs font-extrabold text-white ${
                      m.category === "fault"
                        ? "bg-amber-600"
                        : m.category === "hold"
                          ? "bg-green-700"
                          : "bg-[#572A2B]"
                    }`}
                  >
                    {m.timestamp_label}
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="text-xs font-bold text-[#572B2C]">
                      {m.title}
                    </p>
                    <p className="mt-0.5 text-xs text-[#704342]">
                      {m.description}
                    </p>
                  </div>
                  <Play size={14} className="mt-1 shrink-0 text-[#BD4B20]" />
                </button>
              ))}
            </div>
          </div>
        </section>

        {/* SECTION B & SECTION C */}
        <section className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          {/* B. Element Identification */}
          <div className="rounded-2xl border border-[#EFE5DF] bg-white p-5 shadow-sm">
            <div className="flex items-center gap-2 text-[#572B2C]">
              <Award size={18} className="text-[#BD4B20]" />
              <h2 className="text-sm font-extrabold uppercase tracking-wide">
                B. Element Identification
              </h2>
            </div>
            <p className="mt-3 text-lg font-extrabold text-[#572B2C]">
              {secB.identified_element}
            </p>
            <div className="mt-2 flex flex-wrap gap-2">
              <span className="rounded-full bg-[#FAF7F3] px-2.5 py-1 text-xs font-semibold text-[#704342]">
                {secB.action_type}
              </span>
              {secB.cop_difficulty_category && (
                <span className="rounded-full bg-orange-100 px-2.5 py-1 text-xs font-bold text-orange-800">
                  MFI CoP Category {secB.cop_difficulty_category} (p. {secB.cop_page})
                </span>
              )}
            </div>
            <p className="mt-3 text-xs leading-5 text-[#422522]">
              {secB.explanation}
            </p>
            {secB.uncertainty_note && (
              <div className="mt-3 flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50/70 p-3 text-xs text-amber-900">
                <HelpCircle size={15} className="mt-0.5 shrink-0" />
                <span>{secB.uncertainty_note}</span>
              </div>
            )}
            {secB.visual_evidence?.length > 0 && (
              <ul className="mt-3 list-disc space-y-1 pl-5 text-xs text-[#704342]">
                {secB.visual_evidence.map((ev, i) => (
                  <li key={i}>{ev}</li>
                ))}
              </ul>
            )}
          </div>

          {/* C. What Went Well */}
          <div className="rounded-2xl border border-green-200 bg-white p-5 shadow-sm">
            <div className="flex items-center gap-2 text-green-800">
              <Sparkles size={18} />
              <h2 className="text-sm font-extrabold uppercase tracking-wide">
                C. What Went Well
              </h2>
            </div>
            <ul className="mt-4 space-y-2.5">
              {secC.map((item, i) => (
                <li
                  key={i}
                  className="flex items-start gap-2.5 rounded-xl border border-green-100 bg-green-50/60 p-3 text-xs leading-5 text-green-950"
                >
                  <CheckCircle2
                    size={16}
                    className="mt-0.5 shrink-0 text-green-700"
                  />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>
        </section>

        {/* SECTIONS D, E, F */}
        <section className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          {/* D. Body Position */}
          <div className="rounded-2xl border border-[#EFE5DF] bg-white p-5 shadow-sm">
            <h2 className="text-sm font-extrabold uppercase tracking-wide text-[#572B2C]">
              D. Body Position &amp; Alignment
            </h2>
            <span className="mt-2 inline-block rounded-full bg-[#FAF7F3] px-3 py-1 text-xs font-bold text-[#704342]">
              {secD.status}
            </span>
            <ul className="mt-3 list-disc space-y-2 pl-5 text-xs leading-5 text-[#422522]">
              {(secD.observations || []).map((o, i) => (
                <li key={i}>{o}</li>
              ))}
            </ul>
          </div>

          {/* E. Movement Control & Balance */}
          <div className="rounded-2xl border border-[#EFE5DF] bg-white p-5 shadow-sm">
            <h2 className="text-sm font-extrabold uppercase tracking-wide text-[#572B2C]">
              E. Movement Control &amp; Balance
            </h2>
            <span className="mt-2 inline-block rounded-full bg-[#FAF7F3] px-3 py-1 text-xs font-bold text-[#704342]">
              {secE.status}
            </span>
            <ul className="mt-3 list-disc space-y-2 pl-5 text-xs leading-5 text-[#422522]">
              {(secE.observations || []).map((o, i) => (
                <li key={i}>{o}</li>
              ))}
            </ul>
          </div>

          {/* F. Hold Analysis */}
          <div className="rounded-2xl border border-[#EFE5DF] bg-white p-5 shadow-sm">
            <div className="flex items-center gap-2 text-[#572B2C]">
              <Clock size={16} className="text-[#BD4B20]" />
              <h2 className="text-sm font-extrabold uppercase tracking-wide">
                F. Hold Analysis
              </h2>
            </div>
            <span className="mt-2 inline-block rounded-full bg-blue-50 px-3 py-1 text-xs font-bold text-blue-800">
              {secF.status}
            </span>
            <p className="mt-3 text-xs leading-5 text-[#422522]">
              {secF.summary}
            </p>
            {secF.candidate_holds?.length > 0 && (
              <div className="mt-3 space-y-2">
                {secF.candidate_holds.map((h, i) => (
                  <button
                    key={i}
                    type="button"
                    onClick={() => seekTo(h.start_seconds)}
                    className="w-full rounded-xl border border-green-200 bg-green-50/70 p-2.5 text-left text-xs"
                  >
                    <p className="font-bold text-green-900">
                      {h.start_label} – {h.end_label} (~{h.duration_seconds}s)
                    </p>
                    <p className="mt-0.5 text-[11px] text-green-800">
                      Confidence: {h.confidence} &bull; Judge verification required
                    </p>
                  </button>
                ))}
              </div>
            )}
            <ul className="mt-3 list-disc space-y-1 pl-4 text-[11px] text-[#927B76]">
              {(secF.limitations || []).map((lim, i) => (
                <li key={i}>{lim}</li>
              ))}
            </ul>
          </div>
        </section>

        {/* SECTION G: POSSIBLE EXECUTION FAULTS WITH EVIDENCE IMAGES */}
        <section className="rounded-2xl border border-[#EFE5DF] bg-white p-5 shadow-sm sm:p-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-[#572B2C]">
              <Flag size={18} className="text-[#BD4B20]" />
              <h2 className="text-sm font-extrabold uppercase tracking-wide">
                G. Possible Execution Faults (For Judge Review Only)
              </h2>
            </div>
            <span className="text-xs font-semibold text-[#927B76]">
              Linked to MFI Code of Points &bull; No Automatic Deductions
            </span>
          </div>

          {secG.length === 0 ? (
            <div className="mt-4 rounded-xl border border-green-200 bg-green-50/60 p-4 text-xs text-green-900">
              No sustained execution faults stood out in clearly visible frames.
              Direct visual verification by the human judge is still required.
            </div>
          ) : (
            <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
              {secG.map((fault) => (
                <div
                  key={fault.fault_id}
                  className="flex flex-col justify-between gap-4 rounded-xl border border-amber-200 bg-[#FFFAF6] p-4"
                >
                  <div>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="text-sm font-extrabold text-[#572B2C]">
                        {fault.title}
                      </h3>
                      <button
                        type="button"
                        onClick={() => seekTo(fault.timestamp_seconds)}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-[#BD4B20] px-3 py-1.5 text-xs font-bold text-white hover:bg-[#9E3C19]"
                      >
                        <Play size={12} />
                        Watch at {fault.time_window}
                      </button>
                    </div>

                    <p className="mt-2 text-xs leading-5 text-[#422522]">
                      {fault.description}
                    </p>

                    <div className="mt-3 rounded-lg border border-[#EFE5DF] bg-white p-3 text-xs">
                      <p className="font-bold text-[#572B2C]">
                        Code of Points Criterion: {fault.cop_reference?.criterion} (p.{" "}
                        {fault.cop_reference?.cop_page})
                      </p>
                      <p className="mt-0.5 text-[#704342]">
                        Related Rule: {fault.cop_reference?.related_rule}
                      </p>
                      <p className="mt-0.5 text-[11px] text-[#927B76]">
                        {fault.cop_reference?.reference_deduction_note}
                      </p>
                    </div>

                    <p className="mt-2 text-xs text-[#704342]">
                      <strong>Visual Evidence:</strong>{" "}
                      {fault.visual_evidence_explanation}
                    </p>

                    <div className="mt-2 flex flex-wrap gap-2 text-[11px]">
                      <span className="rounded-full bg-white px-2.5 py-0.5 font-semibold text-[#704342] border border-[#E5D7CE]">
                        Evidence Quality: {fault.evidence_quality}
                      </span>
                      <span className="rounded-full bg-white px-2.5 py-0.5 font-semibold text-[#704342] border border-[#E5D7CE]">
                        Confidence: {fault.confidence}
                      </span>
                      <span className="rounded-full bg-amber-100 px-2.5 py-0.5 font-bold text-amber-900">
                        Human Verification Required
                      </span>
                    </div>
                  </div>

                  {fault.evidence_image_url && (
                    <div className="overflow-hidden rounded-lg border border-[#E5D7CE] bg-black">
                      <img
                        src={apiUrl(fault.evidence_image_url)}
                        alt={`${fault.title} at ${fault.timestamp_label}`}
                        className="max-h-[260px] w-full object-contain"
                      />
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </section>

        {/* SECTIONS H & I */}
        <section className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="rounded-2xl border border-[#EFE5DF] bg-white p-5 shadow-sm">
            <h2 className="text-sm font-extrabold uppercase tracking-wide text-[#572B2C]">
              H. Completion &amp; Landing
            </h2>
            <span className="mt-2 inline-block rounded-full bg-[#FAF7F3] px-3 py-1 text-xs font-bold text-[#704342]">
              {secH.status}
            </span>
            <p className="mt-3 text-xs leading-5 text-[#422522]">
              {secH.summary}
            </p>
            {secH.limitations?.length > 0 && (
              <ul className="mt-2 list-disc space-y-1 pl-5 text-[11px] text-[#927B76]">
                {secH.limitations.map((l, i) => (
                  <li key={i}>{l}</li>
                ))}
              </ul>
            )}
          </div>

          <div className="rounded-2xl border border-[#EFE5DF] bg-white p-5 shadow-sm">
            <div className="flex items-center gap-2 text-[#572B2C]">
              <Eye size={17} className="text-[#BD4B20]" />
              <h2 className="text-sm font-extrabold uppercase tracking-wide">
                I. Video Quality &amp; Assessment Limitations
              </h2>
            </div>
            <span className="mt-2 inline-block rounded-full bg-[#FAF7F3] px-3 py-1 text-xs font-bold text-[#704342]">
              {secI.clarity_status}
            </span>
            <ul className="mt-3 list-disc space-y-1.5 pl-5 text-xs leading-5 text-[#704342]">
              {(secI.limitations || []).map((lim, i) => (
                <li key={i}>{lim}</li>
              ))}
            </ul>
          </div>
        </section>

        {/* SECTION J & HUMAN JUDGE VERIFICATION */}
        <section className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="rounded-2xl border border-[#EFE5DF] bg-white p-5 shadow-sm lg:col-span-6">
            <h2 className="text-sm font-extrabold uppercase tracking-wide text-[#572B2C]">
              J. Overall Performance Summary
            </h2>
            <p className="mt-3 rounded-xl border border-blue-100 bg-blue-50/60 p-4 text-xs leading-6 text-blue-950">
              {secJ.summary_paragraph}
            </p>
            <h3 className="mt-4 text-xs font-extrabold text-[#572B2C]">
              Judge Verification Checklist
            </h3>
            <ul className="mt-2 list-disc space-y-1.5 pl-5 text-xs text-[#704342]">
              {(secJ.judge_verification_checklist || []).map((item, i) => (
                <li key={i}>{item}</li>
              ))}
            </ul>
          </div>

          <div className="rounded-2xl border border-[#EFE5DF] bg-white p-5 shadow-sm lg:col-span-6">
            <div className="flex items-center gap-2 text-[#572B2C]">
              <ClipboardCheck size={18} className="text-[#BD4B20]" />
              <h2 className="text-sm font-extrabold uppercase tracking-wide">
                Official Human Judge Decision
              </h2>
            </div>
            <form onSubmit={handleSaveReview} className="mt-4 space-y-4">
              <div>
                <label className="block text-xs font-bold text-[#572B2C]">
                  Review Status
                </label>
                <select
                  value={reviewStatus}
                  onChange={(e) => setReviewStatus(e.target.value)}
                  className="mt-1.5 w-full rounded-xl border border-[#E5D7CE] bg-white px-3 py-2.5 text-sm"
                >
                  <option value="Pending">Pending Judge Review</option>
                  <option value="Confirmed">Confirmed — Reviewed by Judge</option>
                  <option value="Corrected">Corrected / Relabeled by Judge</option>
                  <option value="Panel Review">Hold for Panel Review</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-bold text-[#572B2C]">
                  Confirmed Official Element (MFI Code of Points)
                </label>
                <input
                  type="text"
                  list="cop-elements-datalist"
                  value={confirmedElement}
                  onChange={(e) => setConfirmedElement(e.target.value)}
                  placeholder="Enter or select official element name..."
                  className="mt-1.5 w-full rounded-xl border border-[#E5D7CE] bg-white px-3 py-2.5 text-sm"
                />
                <datalist id="cop-elements-datalist">
                  {copElements.map((el, idx) => (
                    <option key={`${el.name}-${idx}`} value={el.name} />
                  ))}
                </datalist>
              </div>

              <div>
                <label className="block text-xs font-bold text-[#572B2C]">
                  Judge Remarks
                </label>
                <textarea
                  rows={3}
                  value={judgeComments}
                  onChange={(e) => setJudgeComments(e.target.value)}
                  placeholder="Enter official judging remarks..."
                  className="mt-1.5 w-full rounded-xl border border-[#E5D7CE] bg-white px-3 py-2.5 text-sm"
                />
              </div>

              {saveError && (
                <p className="text-xs font-semibold text-red-600">{saveError}</p>
              )}
              {saveMessage && (
                <p className="text-xs font-semibold text-green-700">
                  {saveMessage}
                </p>
              )}

              <button
                type="submit"
                disabled={savingReview}
                className="inline-flex items-center gap-2 rounded-lg bg-[#BD4B20] px-5 py-2.5 text-xs font-bold text-white hover:bg-[#9E3C19] disabled:opacity-60"
              >
                {savingReview ? "Saving..." : "Save Judge Decision"}
              </button>
            </form>
          </div>
        </section>
      </main>
    </div>
  );
}

export default AnalysisReport;
