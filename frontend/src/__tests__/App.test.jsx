import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "../App";

// Stub fetch so UI tests run deterministically offline
globalThis.fetch = vi.fn(() =>
  Promise.resolve({
    ok: true,
    headers: { get: () => "application/json" },
    json: () =>
      Promise.resolve({
        guides: [],
        items: [],
        sessions: [],
        plans: [],
        attempts: [],
        total_items: 0,
        diverted_count: 0,
        diversion_rate: 0,
        category_counts: {},
        timeline: [],
      }),
  })
);

describe("EcoLens AI App", () => {
  it("renders clean 4-tab navigation and Scan hero in English by default", () => {
    render(<App />);
    expect(screen.getAllByText(/EcoLens/i).length).toBeGreaterThan(0);
    expect(screen.getAllByText("Scan").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Tools").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Insights").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Learn").length).toBeGreaterThan(0);
    expect(screen.getByText(/Drop a waste photo here/i)).toBeInTheDocument();
    expect(screen.getByText("Sign In")).toBeInTheDocument();
  });

  it("translates the ENTIRE interface when switching language to Telugu", () => {
    render(<App />);
    const select = screen.getByLabelText("Select language");
    fireEvent.change(select, { target: { value: "te" } });
    // Every nav tab, hero, dropzone, button & auth label switches to Telugu!
    expect(screen.getAllByText("స్కాన్").length).toBeGreaterThan(0);
    expect(screen.getAllByText("టూల్స్").length).toBeGreaterThan(0);
    expect(screen.getAllByText("నివేదికలు").length).toBeGreaterThan(0);
    expect(screen.getAllByText("నేర్చుకో").length).toBeGreaterThan(0);
    expect(screen.getByText("లాగిన్")).toBeInTheDocument();
    expect(screen.getByText(/చెత్త ఫోటోను ఇక్కడ వేయండి/)).toBeInTheDocument();
    expect(screen.getByText(/ఆయిల్ ఉన్న పిజ్జా బాక్స్/)).toBeInTheDocument();
    // Reset back to English for clean isolation
    fireEvent.change(select, { target: { value: "en" } });
  });

  it("opens Login / Signup modal and switches between Login and Signup", () => {
    render(<App />);
    fireEvent.click(screen.getByText("Sign In"));
    expect(screen.getByText(/Welcome back to EcoLens AI/i)).toBeInTheDocument();
    fireEvent.click(screen.getAllByText("Sign Up")[0]);
    expect(screen.getByText(/Create your EcoLens AI account/i)).toBeInTheDocument();
    fireEvent.click(screen.getByText("Continue as Guest"));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("navigates to Learn tab and opens/closes Voice Eco-Chat drawer", () => {
    render(<App />);
    fireEvent.click(screen.getAllByText("Learn")[0]);
    expect(screen.getByText(/Poster Studio/i)).toBeInTheDocument();

    fireEvent.click(screen.getByLabelText("Open EcoLens Voice Chat"));
    expect(screen.getByLabelText("Start voice recording")).toBeInTheDocument();

    fireEvent.click(screen.getByLabelText("Close chat"));
    expect(screen.getByLabelText("Open EcoLens Voice Chat")).toBeInTheDocument();
  });
});
