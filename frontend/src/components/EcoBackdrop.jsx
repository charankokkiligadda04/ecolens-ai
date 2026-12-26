import { useEffect, useState } from "react";
import { Droplets, Recycle, ShieldCheck, Sprout } from "lucide-react";
import { useLanguage } from "../context/LanguageContext";

const SCENES = [
  { src: "/images/bg-clean-society.jpg", labelKey: "sceneSociety" },
  { src: "/images/community-sorting.jpg", labelKey: "sceneCommunity" },
  { src: "/images/awareness-reuse.jpg", labelKey: "sceneReuse" },
  { src: "/images/hero-eco-bg.jpg", labelKey: "sceneLiving" },
];

export function EcoBackdrop() {
  const { t } = useLanguage();
  const [activeIdx, setActiveIdx] = useState(0);

  useEffect(() => {
    const id = setInterval(() => {
      setActiveIdx((prev) => (prev + 1) % SCENES.length);
    }, 9000);
    return () => clearInterval(id);
  }, []);

  return (
    <div aria-hidden="true" className="pointer-events-none fixed inset-0 -z-10 overflow-hidden">
      {/* MOBILE (< md): Ambient color wash + proportional un-cropped panoramic scene (ZERO heavy zoom!) */}
      <div className="absolute inset-0 md:hidden">
        {SCENES.map((scene, idx) => {
          const active = idx === activeIdx;
          return (
            <img
              key={`mob-amb-${scene.src}`}
              src={scene.src}
              alt=""
              className={`absolute inset-0 h-full w-full scale-105 object-cover object-center blur-2xl transition-opacity duration-[2000ms] ease-in-out ${
                active ? "opacity-[0.18]" : "opacity-0"
              }`}
            />
          );
        })}
        <div
          className="absolute inset-x-0 top-0 mx-auto w-full max-w-2xl overflow-hidden"
          style={{
            WebkitMaskImage: "linear-gradient(to bottom, rgba(0,0,0,0.9) 48%, rgba(0,0,0,0) 100%)",
            maskImage: "linear-gradient(to bottom, rgba(0,0,0,0.9) 48%, rgba(0,0,0,0) 100%)",
          }}
        >
          <div className="relative aspect-[16/10] w-full">
            {SCENES.map((scene, idx) => {
              const active = idx === activeIdx;
              return (
                <img
                  key={`mob-${scene.src}`}
                  src={scene.src}
                  alt=""
                  className={`absolute inset-0 h-full w-full object-cover object-center transition-opacity duration-[1800ms] ease-in-out ${
                    active ? "opacity-[0.42]" : "opacity-0"
                  }`}
                />
              );
            })}
          </div>
        </div>
      </div>

      {/* DESKTOP (md+): Full-bleed smooth crossfading Ken Burns eco-awareness scenes */}
      <div className="hidden md:block">
        {SCENES.map((scene, idx) => {
          const active = idx === activeIdx;
          return (
            <img
              key={scene.src}
              src={scene.src}
              alt=""
              className={`absolute inset-0 h-full w-full object-cover object-center transition-opacity duration-[2200ms] ease-in-out animate-ken-burns ${
                active ? "opacity-[0.36]" : "opacity-0"
              }`}
            />
          );
        })}
      </div>

      {/* Soft translucent sage-white readability veil */}
      <div className="absolute inset-0 bg-gradient-to-b from-[#f3f8f5]/68 via-[#f3f8f5]/60 to-[#f3f8f5]/90 md:from-[#f3f8f5]/72 md:via-[#f3f8f5]/58 md:to-[#f3f8f5]/88" />

      {/* Subtle floating environmental icons along outer edges */}
      <Recycle className="absolute left-[4%] top-[22%] hidden h-9 w-9 text-emerald-600/35 animate-drift-1 lg:block" />
      <Droplets className="absolute right-[5%] top-[28%] hidden h-8 w-8 text-sky-600/35 animate-drift-2 lg:block" />
      <Sprout className="absolute left-[6%] bottom-[18%] hidden h-9 w-9 text-teal-600/35 animate-drift-3 lg:block" />
      <ShieldCheck className="absolute right-[6%] bottom-[22%] hidden h-9 w-9 text-emerald-700/30 animate-drift-4 lg:block" />

      {/* Subtle active scene indicator pill with slideshow progress dots */}
      <div className="fixed bottom-4 left-5 hidden items-center gap-2 rounded-full bg-white/75 px-3 py-1.5 text-[10px] font-semibold text-emerald-900/80 shadow-sm backdrop-blur-md ring-1 ring-emerald-950/[0.06] md:flex">
        <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-500" />
        <span>{t[SCENES[activeIdx].labelKey]}</span>
        <span className="ml-0.5 flex items-center gap-1">
          {SCENES.map((s, i) => (
            <span
              key={`dot-${s.src}`}
              className={`h-1 rounded-full transition-all duration-500 ${
                i === activeIdx ? "w-3 bg-emerald-600" : "w-1 bg-emerald-900/20"
              }`}
            />
          ))}
        </span>
      </div>
    </div>
  );
}
