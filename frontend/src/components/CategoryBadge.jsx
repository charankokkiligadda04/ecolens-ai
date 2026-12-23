import { AlertTriangle, Cpu, Leaf, Recycle, Trash2 } from "lucide-react";
import { getCategoryStyle } from "../utils/imageAndMeta";

const ICONS = {
  biodegradable: Leaf,
  recyclable: Recycle,
  hazardous: AlertTriangle,
  electronic: Cpu,
  residual: Trash2,
};

export function CategoryBadge({ category, size = "md" }) {
  const style = getCategoryStyle(category);
  const Icon = ICONS[category] || Trash2;
  const padding = size === "lg" ? "px-3.5 py-1.5 text-sm" : "px-2.5 py-1 text-xs";
  const iconSize = size === "lg" ? "h-4 w-4" : "h-3.5 w-3.5";

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border font-semibold ${style.bg} ${style.text} ${style.border} ${padding}`}
    >
      <Icon className={iconSize} />
      {style.label}
    </span>
  );
}
