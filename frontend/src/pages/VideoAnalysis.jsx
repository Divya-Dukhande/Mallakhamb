import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Activity,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  CirclePlay,
  Dumbbell,
  FileVideo,
  FlaskConical,
  Info,
  Loader2,
  ShieldCheck,
  Upload,
  Video,
  X,
} from "lucide-react";
import { apiUrl } from "../config/api";

function VideoAnalysis() {
  const navigate = useNavigate();
  const [selectedFile, setSelectedFile] = useState(null);
  const [apparatus, setApparatus] = useState("rope");
  const [movement, setMovement] = useState("mount");
  const [declaredElement, setDeclaredElement] = useState("");
  const [copData, setCopData] = useState(null);
  const [error, setError] = useState("");
  const [statusPhase, setStatusPhase] = useState("idle"); // idle | uploading | processing | completed | failed
  const [analysisId, setAnalysisId] = useState(null);

  const videoUrl = useMemo(
    () => (selectedFile ? URL.createObjectURL(selectedFile) : ""),
    [selectedFile]
  );

  // Load official CoP element options for optional selection
  useEffect(() => {
    fetch(apiUrl("/api/cop-elements"))
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (data?.success && data.apparatus) {
          setCopData(data.apparatus);
        }
      })
      .catch(() => {});
  }, []);

  // Revoke object URL on change/unmount
  useEffect(() => {
    return () => {
      if (videoUrl) URL.revokeObjectURL(videoUrl);
    };
  }, [videoUrl]);

  // Poll backend asynchronously while analysis is pending/processing
  useEffect(() => {
    if (!analysisId || statusPhase !== "processing") return;

    let cancelled = false;
    const interval = setInterval(async () => {
      try {
        const res = await fetch(apiUrl(`/api/analysis/${analysisId}`));
        const data = await res.json();
        if (cancelled) return;

        if (!res.ok || !data.success) {
          throw new Error(data.message || "Failed to check analysis status.");
        }

        const st = data.analysis?.analysis_status;
        if (st === "completed") {
          setStatusPhase("completed");
          clearInterval(interval);
          navigate(`/analysis/${analysisId}`);
        } else if (st === "failed") {
          setStatusPhase("failed");
          setError(
            data.analysis?.error_message ||
              "AI analysis failed for this video. Please check video clarity and try again."
          );
          clearInterval(interval);
        }
      } catch (pollErr) {
        if (!cancelled) {
          setStatusPhase("failed");
          setError(pollErr.message || "Lost connection while polling AI analysis.");
          clearInterval(interval);
        }
      }
    }, 2000);

    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, [analysisId, statusPhase, navigate]);

  const elementOptions = (() => {
    if (!copData || !copData[apparatus]) return [];
    const appObj = copData[apparatus];
    if (movement === "mount") return appObj.mounts || [];
    if (movement === "dismount") return appObj.dismounts || [];
    return [...(appObj.mounts || []), ...(appObj.dismounts || [])];
  })();

  const handleFileChange = (event) => {
    const file = event.target.files?.[0];
    setError("");
    setStatusPhase("idle");
    setAnalysisId(null);

    if (!file) return;

    const validExt = /\.(mp4|mov|avi|mkv|webm|m4v)$/i.test(file.name);
    if (!file.type.startsWith("video/") && !validExt) {
      setError("Please select a valid video file (.mp4, .mov, .avi, .mkv, .webm).");
      setSelectedFile(null);
      event.target.value = "";
      return;
    }

    if (file.size === 0) {
      setError("Selected video file is empty (0 bytes).");
      setSelectedFile(null);
      event.target.value = "";
      return;
    }

    if (file.size > 500 * 1024 * 1024) {
      setError("Video size must be less than 500 MB.");
      setSelectedFile(null);
      event.target.value = "";
      return;
    }

    setSelectedFile(file);
  };

  const removeVideo = () => {
    setSelectedFile(null);
    setStatusPhase("idle");
    setAnalysisId(null);
    setError("");
    const input = document.getElementById("performance-video");
    if (input) input.value = "";
  };

  const formatFileSize = (bytes) => {
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  };

  const isBusy = statusPhase === "uploading" || statusPhase === "processing";

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (isBusy) return;

    if (!selectedFile) {
      setError("Please upload a performance video first.");
      return;
    }

    setError("");
    setStatusPhase("uploading");
    setAnalysisId(null);

    const formData = new FormData();
    formData.append("video", selectedFile);
    formData.append("movement_type", movement);
    formData.append("apparatus", apparatus);
    if (declaredElement.trim()) {
      formData.append("declared_element", declaredElement.trim());
    }

    try {
      const uploadResponse = await fetch(apiUrl("/api/videos/upload"), {
        method: "POST",
        body: formData,
      });
      const uploadData = await uploadResponse.json();
      if (!uploadResponse.ok || !uploadData.success) {
        throw new Error(uploadData.message || "Video upload failed.");
      }

      const videoId = uploadData.video?.id;
      if (!videoId) {
        throw new Error("Backend did not return a video ID.");
      }

      const analysisResponse = await fetch(apiUrl("/api/analysis/start"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ video_id: videoId }),
      });
      const analysisData = await analysisResponse.json();
      if (!analysisResponse.ok || !analysisData.success) {
        throw new Error(
          analysisData.message || "Failed to start AI analysis."
        );
      }

      const newAnalysisId = analysisData.analysis?.id;
      if (!newAnalysisId) {
        throw new Error("Backend did not return an analysis ID.");
      }

      setAnalysisId(newAnalysisId);
      setStatusPhase("processing");
    } catch (err) {
      console.error("Upload/analysis error:", err);
      setStatusPhase("failed");
      setError(
        err.message ||
          "Something went wrong. Please check your backend connection."
      );
    }
  };

  return (
    <div className="min-h-screen bg-[#FAF7F3] text-[#422522]">
      {/* HEADER */}
      <header className="border-b border-[#EDE3DC] bg-white">
        <div className="mx-auto flex max-w-[1400px] items-center justify-between px-5 py-4 sm:px-8">
          <div className="flex items-center gap-3">
            <div className="grid h-10 w-10 place-items-center rounded-xl bg-[#F47B42] text-xl font-extrabold text-white">
              M
            </div>
            <div>
              <h1 className="text-sm font-extrabold text-[#572A2B]">
                Mallakhamb AI
              </h1>
              <p className="text-[10px] text-[#927B76]">
                PERFORMANCE ANALYSIS
              </p>
            </div>
          </div>

          <a
            href="/"
            className="inline-flex items-center gap-2 rounded-lg border border-[#EFE5DF] px-3 py-2 text-xs font-semibold text-[#704342] transition hover:bg-[#FFF5EE]"
          >
            <ArrowLeft size={15} />
            <span className="hidden sm:inline">Back to Dashboard</span>
            <span className="sm:hidden">Back</span>
          </a>
        </div>
      </header>

      {/* MAIN CONTENT */}
      <main className="mx-auto max-w-[1100px] px-5 py-8 sm:px-8 lg:py-10">
        <div className="mb-8">
          <p className="mb-2 text-[10px] font-extrabold tracking-[1.5px] text-[#D65D2E]">
            VIDEO ASSESSMENT
          </p>
          <h2 className="text-2xl font-extrabold text-[#572B2C] sm:text-3xl">
            Upload Performance Video
          </h2>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-[#927B76]">
            Upload a recorded Mallakhamb performance clip. The Python AI pipeline
            will validate the video, analyze body movement and holds, and prepare
            an explainable decision-support report for the human judge.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-6">
          {/* VIDEO UPLOAD SECTION */}
          <section className="rounded-2xl border border-[#EFE5DF] bg-white p-5 shadow-sm sm:p-7">
            <div className="mb-5 flex items-center gap-3 border-b border-[#F2EAE5] pb-4">
              <div className="grid h-10 w-10 place-items-center rounded-xl bg-orange-50 text-orange-600">
                <Video size={21} />
              </div>
              <div>
                <h3 className="text-base font-bold text-[#572B2C]">
                  Performance Video
                </h3>
                <p className="mt-1 text-xs text-[#927B76]">
                  Select a recorded video from your device
                </p>
              </div>
            </div>

            {!selectedFile ? (
              <label
                htmlFor="performance-video"
                className="flex min-h-[240px] cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-[#E7B18F] bg-[#FFFAF6] px-5 py-8 text-center transition hover:border-[#D65D2E] hover:bg-[#FFF5EE]"
              >
                <div className="grid h-16 w-16 place-items-center rounded-2xl bg-[#FCE9DA] text-[#D65D2E]">
                  <Upload size={29} />
                </div>
                <h3 className="mt-5 text-base font-bold text-[#572B2C]">
                  Choose your performance video
                </h3>
                <p className="mt-2 text-sm text-[#927B76]">
                  Click here to browse and select a video
                </p>
                <span className="mt-4 rounded-lg bg-[#BD4B20] px-5 py-2.5 text-xs font-bold text-white">
                  Browse Videos
                </span>
                <p className="mt-4 text-[10px] text-[#A18C84]">
                  Supported formats: MP4, MOV, AVI, MKV, WebM (up to 500 MB)
                </p>
                <input
                  id="performance-video"
                  type="file"
                  accept="video/*,.mp4,.mov,.avi,.mkv,.webm,.m4v"
                  onChange={handleFileChange}
                  className="hidden"
                  disabled={isBusy}
                />
              </label>
            ) : (
              <div className="space-y-4">
                <div className="overflow-hidden rounded-xl bg-black">
                  <video
                    src={videoUrl}
                    controls
                    playsInline
                    className="max-h-[420px] w-full object-contain"
                  >
                    Your browser does not support video playback.
                  </video>
                </div>

                <div className="flex flex-col gap-3 rounded-xl border border-green-100 bg-green-50/60 p-4 sm:flex-row sm:items-center">
                  <div className="grid h-11 w-11 shrink-0 place-items-center rounded-lg bg-white text-green-700">
                    <FileVideo size={22} />
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-bold text-[#572B2C]">
                      {selectedFile.name}
                    </p>
                    <p className="mt-1 text-xs text-[#927B76]">
                      {formatFileSize(selectedFile.size)}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="inline-flex items-center gap-1 text-xs font-semibold text-green-700">
                      <CheckCircle2 size={15} />
                      Selected
                    </span>
                    <button
                      type="button"
                      onClick={removeVideo}
                      disabled={isBusy}
                      className="rounded-lg p-2 text-red-500 transition hover:bg-red-50 disabled:opacity-50"
                      aria-label="Remove selected video"
                    >
                      <X size={18} />
                    </button>
                  </div>
                </div>
              </div>
            )}
          </section>

          {/* APPARATUS & MOVEMENT SELECTION */}
          <section className="rounded-2xl border border-[#EFE5DF] bg-white p-5 shadow-sm sm:p-7">
            <div className="mb-5 flex items-center gap-3 border-b border-[#F2EAE5] pb-4">
              <div className="grid h-10 w-10 place-items-center rounded-xl bg-orange-50 text-orange-600">
                <Activity size={21} />
              </div>
              <div>
                <h3 className="text-base font-bold text-[#572B2C]">
                  Apparatus &amp; Movement Category
                </h3>
                <p className="mt-1 text-xs text-[#927B76]">
                  Rope Mallakhamb is tested and validated; Pole Mallakhamb is experimental
                </p>
              </div>
            </div>

            {/* Apparatus Selector */}
            <div className="mb-5 grid grid-cols-1 gap-3 sm:grid-cols-2">
              <button
                type="button"
                disabled={isBusy}
                onClick={() => {
                  setApparatus("rope");
                  setDeclaredElement("");
                }}
                className={`flex items-center justify-between rounded-xl border p-4 text-left transition ${
                  apparatus === "rope"
                    ? "border-orange-400 bg-orange-50/70 ring-1 ring-orange-200"
                    : "border-[#EFE5DF] bg-white hover:border-orange-200"
                }`}
              >
                <div>
                  <p className="text-sm font-bold text-[#572B2C]">
                    Rope Mallakhamb
                  </p>
                  <p className="mt-0.5 text-xs text-[#927B76]">
                    Validated mounts &amp; dismounts pipeline
                  </p>
                </div>
                <span className="rounded-full bg-green-100 px-2.5 py-1 text-[10px] font-bold text-green-700">
                  Tested
                </span>
              </button>

              <button
                type="button"
                disabled={isBusy}
                onClick={() => {
                  setApparatus("pole");
                  setDeclaredElement("");
                }}
                className={`flex items-center justify-between rounded-xl border p-4 text-left transition ${
                  apparatus === "pole"
                    ? "border-amber-400 bg-amber-50/70 ring-1 ring-amber-200"
                    : "border-[#EFE5DF] bg-white hover:border-amber-200"
                }`}
              >
                <div>
                  <p className="text-sm font-bold text-[#572B2C]">
                    Pole Mallakhamb
                  </p>
                  <p className="mt-0.5 text-xs text-[#927B76]">
                    Reference tables loaded; visual ID requires judge confirmation
                  </p>
                </div>
                <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-1 text-[10px] font-bold text-amber-800">
                  <FlaskConical size={11} />
                  Experimental
                </span>
              </button>
            </div>

            {/* Mount / Dismount / Auto */}
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <button
                type="button"
                disabled={isBusy}
                onClick={() => setMovement("mount")}
                className={`flex items-start gap-3 rounded-xl border p-4 text-left transition ${
                  movement === "mount"
                    ? "border-orange-400 bg-orange-50/70 ring-1 ring-orange-200"
                    : "border-[#EFE5DF] bg-white hover:border-orange-200"
                }`}
              >
                <div className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-orange-100 text-orange-600">
                  <ShieldCheck size={20} />
                </div>
                <div>
                  <h4 className="text-sm font-bold text-[#572B2C]">Mount</h4>
                  <p className="mt-1 text-xs text-[#927B76]">
                    Ascending / catching onto apparatus
                  </p>
                </div>
              </button>

              <button
                type="button"
                disabled={isBusy}
                onClick={() => setMovement("dismount")}
                className={`flex items-start gap-3 rounded-xl border p-4 text-left transition ${
                  movement === "dismount"
                    ? "border-blue-400 bg-blue-50/70 ring-1 ring-blue-200"
                    : "border-[#EFE5DF] bg-white hover:border-blue-200"
                }`}
              >
                <div className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-blue-100 text-blue-600">
                  <Dumbbell size={20} />
                </div>
                <div>
                  <h4 className="text-sm font-bold text-[#572B2C]">Dismount</h4>
                  <p className="mt-1 text-xs text-[#927B76]">
                    Release, descent &amp; mat landing
                  </p>
                </div>
              </button>

              <button
                type="button"
                disabled={isBusy}
                onClick={() => setMovement("auto")}
                className={`flex items-start gap-3 rounded-xl border p-4 text-left transition ${
                  movement === "auto"
                    ? "border-purple-400 bg-purple-50/70 ring-1 ring-purple-200"
                    : "border-[#EFE5DF] bg-white hover:border-purple-200"
                }`}
              >
                <div className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-purple-100 text-purple-700">
                  <Activity size={20} />
                </div>
                <div>
                  <h4 className="text-sm font-bold text-[#572B2C]">Auto Detect</h4>
                  <p className="mt-1 text-xs text-[#927B76]">
                    Let AI infer mount vs. dismount
                  </p>
                </div>
              </button>
            </div>

            {/* Optional Declared Element */}
            <div className="mt-5">
              <label
                htmlFor="declared-element"
                className="block text-xs font-bold text-[#572B2C]"
              >
                Attempted Code of Points Element (Optional)
              </label>
              <select
                id="declared-element"
                disabled={isBusy}
                value={declaredElement}
                onChange={(e) => setDeclaredElement(e.target.value)}
                className="mt-2 w-full rounded-xl border border-[#E5D7CE] bg-white px-3 py-2.5 text-sm text-[#422522] focus:border-[#BD4B20] focus:outline-none"
              >
                <option value="">
                  Not specified — let AI examine video evidence automatically
                </option>
                {elementOptions.map((el) => (
                  <option key={`${el.name}-${el.category}`} value={el.name}>
                    {el.name} (Cat. {el.category}, CoP p.{el.cop_page})
                  </option>
                ))}
              </select>
            </div>
          </section>

          <div className="flex items-start gap-3 rounded-xl border border-blue-100 bg-blue-50/60 p-4">
            <Info size={18} className="mt-0.5 shrink-0 text-blue-600" />
            <p className="text-xs leading-5 text-blue-800">
              AI-generated observations are presented strictly as decision-support
              evidence for human judges, never as automatic official scores or
              confirmed rule violations.
            </p>
          </div>

          {error && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
              {error}
            </div>
          )}

          {statusPhase === "processing" && (
            <div className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4">
              <Loader2
                size={20}
                className="mt-0.5 shrink-0 animate-spin text-amber-700"
              />
              <div>
                <p className="text-sm font-bold text-amber-900">
                  AI analysis in progress (Analysis #{analysisId})...
                </p>
                <p className="mt-1 text-xs leading-5 text-amber-800">
                  Validating video, extracting pose landmarks, evaluating body
                  alignment, holds, and Code of Points observations. You will be
                  redirected to the Judge Report automatically once complete.
                </p>
              </div>
            </div>
          )}

          <div className="flex flex-col-reverse items-stretch justify-between gap-3 sm:flex-row sm:items-center">
            <a
              href="/"
              className="inline-flex items-center justify-center gap-2 rounded-lg border border-[#E8DCD4] bg-white px-5 py-3 text-xs font-semibold text-[#704342] transition hover:bg-[#FFF5EE]"
            >
              <ArrowLeft size={15} />
              Back to Dashboard
            </a>

            <button
              type="submit"
              disabled={isBusy}
              className="inline-flex items-center justify-center gap-2 rounded-lg bg-[#BD4B20] px-6 py-3 text-xs font-bold text-white shadow-sm transition hover:bg-[#9E3C19] disabled:cursor-not-allowed disabled:opacity-60"
            >
              {isBusy ? (
                <>
                  <Loader2 size={16} className="animate-spin" />
                  {statusPhase === "uploading"
                    ? "Uploading Video..."
                    : "Running AI Analysis..."}
                </>
              ) : (
                <>
                  <CirclePlay size={17} />
                  Submit &amp; Analyze Video
                  <ArrowRight size={15} />
                </>
              )}
            </button>
          </div>
        </form>

        <footer className="mt-10 border-t border-[#EDE3DC] py-5 text-center">
          <p className="text-[10px] text-[#927B76]">
            Mallakhamb AI — Performance Analysis &amp; Judge Decision-Support System
          </p>
        </footer>
      </main>
    </div>
  );
}

export default VideoAnalysis;
