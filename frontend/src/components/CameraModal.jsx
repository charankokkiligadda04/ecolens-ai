import { useCallback, useEffect, useRef, useState } from "react";
import { Camera, RefreshCw, X } from "lucide-react";

export function CameraModal({ open, onClose, onCapture, onFallback, title = "Take Photo" }) {
  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const [facing, setFacing] = useState("environment");
  const [starting, setStarting] = useState(true);
  const [camError, setCamError] = useState("");

  const stopStream = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
  }, []);

  const startCamera = useCallback(
    async (mode) => {
      stopStream();
      setStarting(true);
      setCamError("");
      if (
        typeof navigator === "undefined" ||
        !navigator.mediaDevices ||
        !navigator.mediaDevices.getUserMedia
      ) {
        setStarting(false);
        setCamError("Live camera isn't available in this browser.");
        return;
      }
      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: { ideal: mode }, width: { ideal: 1280 }, height: { ideal: 960 } },
          audio: false,
        });
        streamRef.current = stream;
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          await videoRef.current.play().catch(() => {});
        }
      } catch (err) {
        // Retry without strict facingMode on laptops/desktops with a single webcam
        try {
          const stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
          streamRef.current = stream;
          if (videoRef.current) {
            videoRef.current.srcObject = stream;
            await videoRef.current.play().catch(() => {});
          }
        } catch {
          setCamError(
            err?.name === "NotAllowedError"
              ? "Camera permission denied. Please allow camera access or use Upload Photo."
              : "Could not open camera on this device."
          );
        }
      } finally {
        setStarting(false);
      }
    },
    [stopStream]
  );

  useEffect(() => {
    if (!open) {
      stopStream();
      return;
    }
    startCamera(facing);
    const onKey = (e) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      stopStream();
    };
  }, [open, facing, startCamera, stopStream, onClose]);

  const handleCapture = () => {
    const video = videoRef.current;
    if (!video || !video.videoWidth || !video.videoHeight) return;
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob(
      (blob) => {
        if (!blob) return;
        const file = new File([blob], `camera-photo-${Date.now()}.jpg`, { type: "image/jpeg" });
        stopStream();
        onCapture(file);
        onClose();
      },
      "image/jpeg",
      0.9
    );
  };

  if (!open) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={title}
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/85 p-3 backdrop-blur-sm sm:p-6"
      onClick={onClose}
    >
      <div
        className="relative flex w-full max-w-lg flex-col overflow-hidden rounded-3xl border border-white/15 bg-slate-900 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Top bar */}
        <div className="flex items-center justify-between border-b border-white/10 px-4 py-3 text-white">
          <div className="flex items-center gap-2 text-sm font-bold">
            <Camera className="h-4 w-4 text-emerald-400" />
            <span>{title}</span>
          </div>
          <div className="flex items-center gap-2">
            {!camError && (
              <button
                type="button"
                onClick={() => setFacing((prev) => (prev === "environment" ? "user" : "environment"))}
                title="Switch camera"
                aria-label="Switch camera"
                className="flex h-8 w-8 items-center justify-center rounded-full bg-white/10 text-white transition hover:bg-white/20"
              >
                <RefreshCw className="h-4 w-4" />
              </button>
            )}
            <button
              type="button"
              onClick={onClose}
              aria-label="Close camera"
              className="flex h-8 w-8 items-center justify-center rounded-full bg-white/10 text-white transition hover:bg-rose-500"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        {/* Live video viewfinder */}
        <div className="relative flex aspect-[4/3] w-full items-center justify-center overflow-hidden bg-black sm:aspect-[16/10]">
          {!camError ? (
            <video
              ref={videoRef}
              autoPlay
              playsInline
              muted
              className="h-full w-full object-cover"
            />
          ) : (
            <div className="max-w-xs space-y-3 px-4 text-center text-sm text-slate-200">
              <p>{camError}</p>
              {onFallback && (
                <button
                  type="button"
                  onClick={() => {
                    onClose();
                    onFallback();
                  }}
                  className="rounded-full bg-emerald-600 px-4 py-2 text-xs font-bold text-white transition hover:bg-emerald-500"
                >
                  Open Device Picker
                </button>
              )}
            </div>
          )}
          {starting && !camError && (
            <div className="pointer-events-none absolute inset-0 flex items-center justify-center bg-slate-950/60 text-xs font-semibold text-emerald-200">
              Opening camera…
            </div>
          )}
        </div>

        {/* Bottom shutter control */}
        {!camError && (
          <div className="flex items-center justify-center bg-slate-900 py-4">
            <button
              type="button"
              onClick={handleCapture}
              disabled={starting}
              aria-label="Capture photo"
              className="flex h-16 w-16 items-center justify-center rounded-full border-4 border-white bg-emerald-500 text-white shadow-lg transition hover:scale-105 hover:bg-emerald-400 active:scale-95 disabled:opacity-50"
            >
              <Camera className="h-6 w-6" />
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
