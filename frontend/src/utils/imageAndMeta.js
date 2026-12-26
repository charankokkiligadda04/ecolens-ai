/**
 * Client-side image compression before upload.
 * Keeps uploads fast and dramatically reduces Groq free-tier token usage!
 */
export async function compressImageFile(file, maxDimension = 1280, quality = 0.88) {
  if (!file || !file.type.startsWith("image/")) return file;
  const standardMime = ["image/jpeg", "image/png", "image/webp"].includes(file.type.toLowerCase());
  // Always convert non-standard image formats (like .avif) to JPEG so Vision APIs accept them!
  if (standardMime && file.size < 180 * 1024) return file;

  return new Promise((resolve) => {
    const img = new Image();
    const url = URL.createObjectURL(file);
    img.onload = () => {
      URL.revokeObjectURL(url);
      let { width, height } = img;
      if (standardMime && width <= maxDimension && height <= maxDimension) {
        resolve(file);
        return;
      }
      if (width > maxDimension || height > maxDimension) {
        if (width > height) {
          height = Math.round((height * maxDimension) / width);
          width = maxDimension;
        } else {
          width = Math.round((width * maxDimension) / height);
          height = maxDimension;
        }
      }
      const canvas = document.createElement("canvas");
      canvas.width = width;
      canvas.height = height;
      const ctx = canvas.getContext("2d");
      if (!ctx) {
        resolve(file);
        return;
      }
      ctx.drawImage(img, 0, 0, width, height);
      canvas.toBlob(
        (blob) => {
          if (!blob) {
            resolve(file);
            return;
          }
          const cleanName = (file.name || "photo").replace(/\.[^.]+$/, "") + ".jpg";
          resolve(new File([blob], cleanName, { type: "image/jpeg" }));
        },
        "image/jpeg",
        quality
      );
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      resolve(file);
    };
    img.src = url;
  });
}

export const CATEGORY_STYLES = {
  biodegradable: {
    label: "Biodegradable",
    short: "Wet / Compost",
    color: "#10B981",
    bg: "bg-emerald-50",
    text: "text-emerald-800",
    border: "border-emerald-200",
    ring: "ring-emerald-500/20",
    bar: "bg-emerald-500",
  },
  recyclable: {
    label: "Recyclable",
    short: "Dry / Clean",
    color: "#0EA5E9",
    bg: "bg-sky-50",
    text: "text-sky-800",
    border: "border-sky-200",
    ring: "ring-sky-500/20",
    bar: "bg-sky-500",
  },
  hazardous: {
    label: "Hazardous",
    short: "Toxic / Bio-Med",
    color: "#F43F5E",
    bg: "bg-rose-50",
    text: "text-rose-800",
    border: "border-rose-200",
    ring: "ring-rose-500/20",
    bar: "bg-rose-500",
  },
  electronic: {
    label: "Electronic",
    short: "E-Waste Center",
    color: "#F59E0B",
    bg: "bg-amber-50",
    text: "text-amber-900",
    border: "border-amber-200",
    ring: "ring-amber-500/20",
    bar: "bg-amber-500",
  },
  residual: {
    label: "Residual",
    short: "Non-Recyclable",
    color: "#64748B",
    bg: "bg-slate-100",
    text: "text-slate-700",
    border: "border-slate-200",
    ring: "ring-slate-400/20",
    bar: "bg-slate-500",
  },
};

export function getCategoryStyle(category) {
  return CATEGORY_STYLES[category] || CATEGORY_STYLES.residual;
}

export function formatRelativeDate(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  return d.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}
