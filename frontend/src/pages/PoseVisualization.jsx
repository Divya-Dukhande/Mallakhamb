import { useCallback, useEffect, useRef, useState } from "react";
import { Download, Pause, Play, RotateCcw } from "lucide-react";
import WorkspaceLayout from "../components/WorkspaceLayout";
import { apiUrl } from "../config/api";

// Standard MediaPipe 33-landmark pose connections
const POSE_CONNECTIONS = [
  [0, 1], [1, 2], [2, 3], [3, 7],
  [0, 4], [4, 5], [5, 6], [6, 8],
  [9, 10],
  [11, 12], [11, 23], [12, 24], [23, 24],
  [11, 13], [13, 15], [15, 17], [15, 19], [15, 21], [17, 19],
  [12, 14], [14, 16], [16, 18], [16, 20], [16, 22], [18, 20],
  [23, 25], [25, 27], [27, 29], [27, 31], [29, 31],
  [24, 26], [26, 28], [28, 30], [28, 32], [30, 32],
];

function PoseVisualization() {
  const origVideoRef = useRef(null);
  const overlayVideoRef = useRef(null);
  const canvasRef = useRef(null);

  const [items, setItems] = useState([]);
  const [selectedKey, setSelectedKey] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [speed, setSpeed] = useState(1);

  const [landmarksState, setLandmarksState] = useState({
    url: "",
    data: null,
    error: "",
  });
  const [showSkeleton, setShowSkeleton] = useState(true);

  useEffect(() => {
    fetch(apiUrl("/api/analytics/pose-visualizations"))
      .then((res) => res.json())
      .then((data) => {
        if (!data.success) {
          throw new Error(data.message || "Unable to load pose visualizations.");
        }
        const combined = [...(data.uploaded || []), ...(data.dataset || [])];
        setItems(combined);
        if (combined.length > 0) {
          setSelectedKey(combined[0].key);
        }
      })
      .catch((err) => {
        setError(err.message || "Failed to load pose videos.");
      })
      .finally(() => setLoading(false));
  }, []);

  const current = items.find((i) => i.key === selectedKey) || null;
  const activeUrl = current?.landmarks_url || "";
  const landmarksData =
    activeUrl && landmarksState.url === activeUrl ? landmarksState.data : null;
  const landmarksError =
    activeUrl && landmarksState.url === activeUrl ? landmarksState.error : "";
  const landmarksLoading = Boolean(activeUrl && landmarksState.url !== activeUrl);

  useEffect(() => {
    if (!activeUrl) {
      return undefined;
    }

    let cancelled = false;
    fetch(apiUrl(activeUrl))
      .then((res) => res.json())
      .then((data) => {
        if (cancelled) return;
        if (!data.success) {
          throw new Error(data.message || "Unable to load pose landmarks.");
        }
        setLandmarksState({ url: activeUrl, data, error: "" });
      })
      .catch((err) => {
        if (!cancelled) {
          setLandmarksState({
            url: activeUrl,
            data: null,
            error: err.message || "Unable to load landmarks CSV.",
          });
        }
      });

    return () => {
      cancelled = true;
    };
  }, [activeUrl]);

  const drawSkeletonFrame = useCallback(() => {
    const canvas = canvasRef.current;
    const video = overlayVideoRef.current;
    if (!canvas || !video) return;

    const parent = canvas.parentElement;
    if (!parent) return;

    const boxW = parent.clientWidth;
    const boxH = parent.clientHeight;
    if (!boxW || !boxH) return;

    if (canvas.width !== boxW || canvas.height !== boxH) {
      canvas.width = boxW;
      canvas.height = boxH;
    }

    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.clearRect(0, 0, boxW, boxH);

    if (!showSkeleton || !landmarksData?.frames || !video.videoWidth || !video.videoHeight) {
      return;
    }

    const fps = Number(landmarksData.fps) || 30;
    const rawIdx = Math.round(video.currentTime * fps);
    const frameLandmarks =
      landmarksData.frames[rawIdx] ||
      landmarksData.frames[rawIdx - 1] ||
      landmarksData.frames[rawIdx + 1];

    if (!frameLandmarks) return;

    // Fit normalized coordinates accurately inside object-contain video box
    const videoAspect = video.videoWidth / video.videoHeight;
    const boxAspect = boxW / boxH;
    let renderW = boxW;
    let renderH = boxH;
    let offsetX = 0;
    let offsetY = 0;

    if (videoAspect > boxAspect) {
      renderH = boxW / videoAspect;
      offsetY = (boxH - renderH) / 2;
    } else {
      renderW = boxH * videoAspect;
      offsetX = (boxW - renderW) / 2;
    }

    const toPx = (lm) => [offsetX + lm[0] * renderW, offsetY + lm[1] * renderH];

    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.strokeStyle = "#00FF44";
    ctx.lineWidth = 3;

    for (const [a, b] of POSE_CONNECTIONS) {
      const lmA = frameLandmarks[a];
      const lmB = frameLandmarks[b];
      if (!lmA || !lmB) continue;
      if (lmA[2] < 0.35 || lmB[2] < 0.35) continue;
      const [x1, y1] = toPx(lmA);
      const [x2, y2] = toPx(lmB);
      ctx.beginPath();
      ctx.moveTo(x1, y1);
      ctx.lineTo(x2, y2);
      ctx.stroke();
    }

    for (let idx = 0; idx < frameLandmarks.length; idx++) {
      const lm = frameLandmarks[idx];
      if (!lm || lm[2] < 0.35) continue;
      const [x, y] = toPx(lm);
      ctx.beginPath();
      ctx.arc(x, y, idx <= 10 ? 2.5 : 4, 0, Math.PI * 2);
      ctx.fillStyle = idx <= 10 ? "#86EFAC" : "#EF4444";
      ctx.fill();
      ctx.lineWidth = 1.25;
      ctx.strokeStyle = "#00FF44";
      ctx.stroke();
    }
  }, [landmarksData, showSkeleton]);

  useEffect(() => {
    let rafId = null;
    const tick = () => {
      drawSkeletonFrame();
      rafId = requestAnimationFrame(tick);
    };
    rafId = requestAnimationFrame(tick);
    return () => {
      if (rafId) cancelAnimationFrame(rafId);
    };
  }, [drawSkeletonFrame]);

  const syncPlay = () => {
    origVideoRef.current?.play().catch(() => {});
    overlayVideoRef.current?.play().catch(() => {});
  };

  const syncPause = () => {
    origVideoRef.current?.pause();
    overlayVideoRef.current?.pause();
  };

  const syncRestart = () => {
    if (origVideoRef.current) origVideoRef.current.currentTime = 0;
    if (overlayVideoRef.current) overlayVideoRef.current.currentTime = 0;
    drawSkeletonFrame();
  };

  const applySpeed = (rate) => {
    setSpeed(rate);
    if (origVideoRef.current) origVideoRef.current.playbackRate = rate;
    if (overlayVideoRef.current) overlayVideoRef.current.playbackRate = rate;
  };

  return (
    <WorkspaceLayout
      title="Pose Visualization"
      breadcrumb="Workspace / Pose Visualization"
      badgeText="Technical Pose Overlay"
    >
      <div className="mb-5 rounded-2xl border border-[#EFE5DF] bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h3 className="text-sm font-extrabold text-[#572B2C]">
              Original Video vs. Green Skeleton Overlay
            </h3>
            <p className="mt-0.5 text-xs text-[#927B76]">
              Technical MediaPipe PoseLandmarker verification view rendered over
              original footage using extracted 33-joint landmarks (kept separate
              from the simplified judge-facing report).
            </p>
          </div>

          <div className="min-w-[280px]">
            <label className="block text-[11px] font-bold text-[#572B2C]">
              Select Performance Video
            </label>
            <select
              value={selectedKey}
              onChange={(e) => setSelectedKey(e.target.value)}
              className="mt-1 w-full rounded-xl border border-[#E5D7CE] bg-white px-3 py-2 text-xs font-semibold"
            >
              {items.map((item) => (
                <option key={item.key} value={item.key}>
                  [{item.source === "mysql" ? "MySQL Upload" : "Rope Dataset"}
                  {String(item.apparatus).toLowerCase() === "pole" ? " • Pole Experimental" : ""}]{" "}
                  {item.title}
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      {error && (
        <div className="mb-5 rounded-xl border border-red-200 bg-red-50 p-4 text-xs text-red-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="rounded-2xl border border-[#EFE5DF] bg-white p-8 text-center text-xs text-[#927B76]">
          Loading pose visualization videos...
        </div>
      ) : !current ? (
        <div className="rounded-2xl border border-[#EFE5DF] bg-white p-8 text-center text-xs text-[#927B76]">
          No pose overlay videos available yet.
        </div>
      ) : (
        <div className="space-y-5">
          {/* Synchronized Playback Bar */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#EFE5DF] bg-white p-4 shadow-sm">
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={syncPlay}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#BD4B20] px-3.5 py-2 text-xs font-bold text-white"
              >
                <Play size={13} />
                Play Both
              </button>
              <button
                type="button"
                onClick={syncPause}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[#E5D7CE] px-3.5 py-2 text-xs font-bold text-[#572B2C]"
              >
                <Pause size={13} />
                Pause Both
              </button>
              <button
                type="button"
                onClick={syncRestart}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[#E5D7CE] px-3.5 py-2 text-xs font-bold text-[#572B2C]"
              >
                <RotateCcw size={13} />
                Restart
              </button>

              <label className="ml-2 inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-green-200 bg-green-50 px-3 py-1.5 text-xs font-bold text-green-800">
                <input
                  type="checkbox"
                  checked={showSkeleton}
                  onChange={(e) => setShowSkeleton(e.target.checked)}
                  className="accent-green-600"
                />
                Green Skeleton Overlay
              </label>
            </div>

            <div className="flex flex-wrap items-center gap-1.5">
              <span className="mr-1 text-xs font-semibold text-[#927B76]">
                Speed:
              </span>
              {[0.25, 0.5, 1].map((r) => (
                <button
                  key={r}
                  type="button"
                  onClick={() => applySpeed(r)}
                  className={`rounded-md px-2.5 py-1 text-xs font-bold ${
                    speed === r
                      ? "bg-[#572A2B] text-white"
                      : "border border-[#E5D7CE] bg-[#FAF7F3] text-[#572B2C]"
                  }`}
                >
                  {r}x
                </button>
              ))}
            </div>
          </div>

          {/* Side-by-side Video Players */}
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            <div className="rounded-2xl border border-[#EFE5DF] bg-white p-4 shadow-sm">
              <h4 className="mb-3 text-xs font-extrabold uppercase tracking-wide text-[#572B2C]">
                Original Recorded Video
              </h4>
              {current.original_video_url ? (
                <div className="flex h-[460px] items-center justify-center overflow-hidden rounded-xl bg-black">
                  <video
                    key={`orig-${current.original_video_url}`}
                    ref={origVideoRef}
                    src={apiUrl(current.original_video_url)}
                    controls
                    playsInline
                    className="h-full w-full object-contain"
                  />
                </div>
              ) : (
                <div className="rounded-xl bg-[#FAF7F3] p-8 text-center text-xs text-[#927B76]">
                  Original video unavailable.
                </div>
              )}
            </div>

            <div className="rounded-2xl border border-green-200 bg-white p-4 shadow-sm">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <h4 className="text-xs font-extrabold uppercase tracking-wide text-green-800">
                  Green Skeleton Overlay ({landmarksLoading ? "Loading landmarks..." : landmarksData ? `${landmarksData.frameCount} frames` : "Landmarks"})
                </h4>
                {current.pose_video_url && (
                  <a
                    href={apiUrl(current.pose_video_url)}
                    download
                    className="inline-flex items-center gap-1 rounded-md border border-green-200 bg-green-50 px-2.5 py-1 text-[11px] font-bold text-green-800 hover:bg-green-100"
                  >
                    <Download size={12} />
                    Exported .mp4
                  </a>
                )}
              </div>

              {current.original_video_url ? (
                <div className="relative flex h-[460px] items-center justify-center overflow-hidden rounded-xl bg-black">
                  <video
                    key={`overlay-${current.original_video_url}`}
                    ref={overlayVideoRef}
                    src={apiUrl(current.original_video_url)}
                    controls
                    muted
                    playsInline
                    onLoadedMetadata={drawSkeletonFrame}
                    onSeeked={drawSkeletonFrame}
                    onTimeUpdate={drawSkeletonFrame}
                    className="h-full w-full object-contain"
                  />
                  <canvas
                    ref={canvasRef}
                    className="pointer-events-none absolute inset-0 h-full w-full"
                  />
                </div>
              ) : (
                <div className="rounded-xl border border-dashed border-[#E5D7CE] bg-[#FFFAF6] p-8 text-center text-xs text-[#927B76]">
                  Video source unavailable for skeleton overlay.
                </div>
              )}

              {landmarksError && (
                <p className="mt-2 text-[11px] text-amber-700">
                  {landmarksError}
                </p>
              )}
            </div>
          </div>

          {/* Metadata Strip */}
          <div className="grid grid-cols-2 gap-3 rounded-2xl border border-[#EFE5DF] bg-white p-4 shadow-sm sm:grid-cols-4">
            <div>
              <p className="text-[10px] font-bold uppercase text-[#927B76]">
                Apparatus &amp; Category
              </p>
              <p className="mt-1 text-xs font-bold text-[#572B2C]">
                {String(current.apparatus || "rope").toUpperCase()}
                {String(current.apparatus).toLowerCase() === "pole" ? " (Experimental)" : ""} &bull;{" "}
                {current.category}
              </p>
            </div>
            <div>
              <p className="text-[10px] font-bold uppercase text-[#927B76]">
                Element / Label
              </p>
              <p className="mt-1 text-xs font-bold text-[#572B2C]">
                {current.identified_element}
              </p>
            </div>
            <div>
              <p className="text-[10px] font-bold uppercase text-[#927B76]">
                Duration &amp; FPS
              </p>
              <p className="mt-1 text-xs font-bold text-[#572B2C]">
                {current.duration_label || "N/A"}{" "}
                {current.fps ? `(${current.fps} fps)` : ""}
              </p>
            </div>
            <div>
              <p className="text-[10px] font-bold uppercase text-[#927B76]">
                Pose Tracking Coverage
              </p>
              <p className="mt-1 text-xs font-bold text-[#572B2C]">
                {current.detection_coverage_ratio !== undefined &&
                current.detection_coverage_ratio !== null
                  ? `${Math.round(current.detection_coverage_ratio * 100)}% (${current.quality_tier})`
                  : "See technical logs"}
              </p>
            </div>
          </div>
        </div>
      )}
    </WorkspaceLayout>
  );
}

export default PoseVisualization;
