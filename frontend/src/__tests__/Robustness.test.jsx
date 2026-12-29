import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ErrorBoundary } from "../components/ErrorBoundary";
import { LanguageProvider } from "../context/LanguageContext";
import { ResultCard } from "../components/ResultCard";

function Bomb() {
  throw new Error("boom");
}

describe("ErrorBoundary", () => {
  it("shows a recoverable fallback instead of a blank screen", () => {
    const spy = vi.spyOn(console, "error").mockImplementation(() => {});
    render(
      <ErrorBoundary>
        <Bomb />
      </ErrorBoundary>
    );
    expect(screen.getByRole("alert")).toHaveTextContent(/Something went wrong/i);
    expect(screen.getByRole("button", { name: /Try again/i })).toBeInTheDocument();
    spy.mockRestore();
  });
});

describe("ResultCard uncertainty and image quality UI", () => {
  it("renders quality warnings, confidence level and low-confidence review", () => {
    const result = {
      input_type: "image",
      items: [
        {
          item_name: "Plastic bottle",
          material: "plastic",
          category: "recyclable",
          bin_label: "Blue Bin",
          confidence: 0.4,
          confidence_level: "low",
          uncertainty: 0.6,
          is_uncertain: true,
          explanation: "Looks like a clean bottle.",
          disposal_steps: ["Rinse", "Blue bin"],
          recycling_reuse_tips: ["Refill"],
        },
      ],
      quality_warnings: ["The photo looks blurry."],
      rag_sources: [
        {
          source: "materials/plastic.md",
          section: "PET",
          excerpt: "PET bottles are recyclable.",
          source_url: "https://cpcb.nic.in/",
          organization: "Test Org",
        },
      ],
    };
    render(
      <LanguageProvider>
        <ResultCard result={result} previewUrl={null} />
      </LanguageProvider>
    );
    expect(screen.getByText(/Photo quality note/i)).toBeInTheDocument();
    expect(screen.getByText(/The photo looks blurry/i)).toBeInTheDocument();
    expect(screen.getAllByText(/low confidence/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/please check this item/i)).toBeInTheDocument();
  });
});
