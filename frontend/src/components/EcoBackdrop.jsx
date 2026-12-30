import { useEffect, useState } from "react";
import { Cpu, Leaf, Radar, Recycle, ScanLine } from "lucide-react";

const PINGS = [
  { Icon: ScanLine, label: "SCAN / WASTE PHOTO", x: "left-[4%]", y: "top-[24%]", color: "text-cyan-600/40", cls: "animate-drift-1" },
  { Icon: Recycle, label: "RECYCLE / CLEAN DRY", x: "right-[5%]", y: "top-[30%]", color: "text-emerald-600/40", cls: "animate-drift-2" },
  { Icon: Leaf, label: "COMPOST / WET WASTE", x: "left-[6%]", y: "bottom-[20%]", color: "text-teal-600/40", cls: "animate-drift-3" },
  { Icon: Cpu, label: "E-WASTE / DROP-OFF", x: "right-[6%]", y: "bottom-[24%]", color: "text-indigo-500/35", cls: "animate-drift-4" },
];

/**
 * Tech-lab backdrop: drifting grid, colour aurora, slow scanline
 * and floating HUD telemetry markers. Pure CSS, no heavy images.
 */
export function EcoBackdrop() {
  const [tick, setTick] = useState(0);

  useEffect(() => {
    const id = setInterval(() => setTick((v) => (v + 1) % 4), 4000);
    return () => clearInterval(id);
  }, []);

  return (
    <div aria-hidden="true" className="pointer-events-none fixed inset-0 -z-10 overflow-hidden">
      {/* Slow animated technical grid */}
      <div
        className="absolute inset-0 animate-grid-shift opacity-70"
        style={{
          backgroundImage:
            "linear-gradient(rgba(8, 145, 178, 0.09) 1px, transparent 1px), linear-gradient(90deg, rgba(8, 145, 178, 0.09) 1px, transparent 1px)",
          backgroundSize: "48px 48px",
          maskImage: "radial-gradient(ellipse 80% 70% at 50% 40%, black 50%, transparent 100%)",
          WebkitMaskImage: "radial-gradient(ellipse 80% 70% at 50% 40%, black 50%, transparent 100%)",
        }}
      />

      {/* Soft colour aurora blobs */}
      <div className="absolute -left-24 top-[-8%] h-[420px] w-[420px] rounded-full bg-cyan-400/20 blur-3xl" />
      <div className="absolute right-[-10%] top-[18%] h-[360px] w-[360px] rounded-full bg-emerald-400/20 blur-3xl" />
      <div className="absolute bottom-[-12%] left-[30%] h-[380px] w-[380px] rounded-full bg-teal-300/20 blur-3xl" />

      {/* Slow vertical scanline sweep */}
      <div className="absolute inset-x-0 top-0 h-px animate-scanline bg-gradient-to-r from-transparent via-cyan-400/60 to-transparent shadow-[0_0_18px_rgba(34,211,238,0.6)]" />

      {/* Floating tech markers on wide screens */}
      {PINGS.map(({ Icon, x, y, color, cls }, i) => (
        <div
          key={i}
          className={`absolute ${x} ${y} hidden items-center gap-2 rounded-lg border border-cyan-900/10 bg-white/60 px-2.5 py-1.5 font-mono text-[10px] font-semibold tracking-[0.14em] text-slate-500 shadow-sm backdrop-blur-md lg:flex ${cls} ${
            tick === i ? "ring-1 ring-cyan-400/50" : ""
          }`}
        >
          <Icon className={`h-3.5 w-3.5 ${color}`} />
          {PINGS[i].label}
        </div>
      ))}

      {/* Bottom-left telemetry badge */}
      <div className="fixed bottom-4 left-5 hidden items-center gap-2 rounded-lg border border-slate-200/80 bg-white/80 px-3 py-1.5 font-mono text-[10px] font-semibold tracking-[0.14em] text-slate-500 shadow-sm backdrop-blur-md md:flex">
        <Radar className="h-3.5 w-3.5 text-cyan-600" />
        <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-500 shadow-[0_0_8px_#10b981]" />
        SORT SMART / LIVE
        <Leaf className="h-3 w-3 text-emerald-600" />
      </div>
    </div>
  );
}
