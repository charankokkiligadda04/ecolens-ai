import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";

const authJson = {
  token: "test-token",
  user: { id: "u1", name: "Test User", email: "test@example.com" },
};

globalThis.fetch = vi.fn((url) => {
  const path = String(url);
  if (path.includes("/api/auth/login") || path.includes("/api/auth/signup")) {
    return Promise.resolve({ ok: true, headers: { get: () => "application/json" }, json: () => Promise.resolve(authJson) });
  }
  return Promise.resolve({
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
  });
});

// Each test must start as a fresh guest; login writes the session to localStorage.
beforeEach(() => {
  window.localStorage?.clear();
});

/** Open the login modal, fill it, and press submit inside the form. */
async function signIn() {
  fireEvent.click(screen.getByRole("button", { name: "Sign In" }));
  const email = document.querySelector('input[type="email"]');
  const password = document.querySelector('input[type="password"]');
  expect(email).toBeTruthy();
  expect(password).toBeTruthy();
  fireEvent.change(email, { target: { value: "test@example.com" } });
  fireEvent.change(password, { target: { value: "password123" } });
  fireEvent.submit(email.form);
}

describe("Account menu", () => {
  it("opens, shows options, and closes when clicking outside", async () => {
    render(<App />);
    await signIn();

    const trigger = await screen.findByLabelText("Open account menu");
    fireEvent.click(trigger);
    expect(trigger).toHaveAttribute("aria-expanded", "true");

    expect(screen.getByRole("menuitem", { name: "Scan" })).toBeInTheDocument();
    expect(screen.getByRole("menuitem", { name: "Change password" })).toBeInTheDocument();
    expect(screen.getByRole("menuitem", { name: "Sign Out" })).toBeInTheDocument();

    fireEvent.mouseDown(document.body);
    await waitFor(() => expect(trigger).toHaveAttribute("aria-expanded", "false"));
  });

  it("opens the password form from the menu and returns back", async () => {
    render(<App />);
    await signIn();

    const trigger = await screen.findByLabelText("Open account menu");
    fireEvent.click(trigger);
    fireEvent.click(screen.getByRole("menuitem", { name: "Change password" }));

    expect(screen.getByText("Current password")).toBeInTheDocument();
    expect(screen.getByText("New password")).toBeInTheDocument();

    fireEvent.click(screen.getByText("Back"));
    expect(screen.getByRole("menuitem", { name: "Scan" })).toBeInTheDocument();
  });
});

describe("Dark mode", () => {
  it("switches the document root to dark and back", async () => {
    render(<App />);
    const toggle = await screen.findByRole("button", { name: /Switch to dark mode/i });
    expect(document.documentElement.classList.contains("dark")).toBe(false);

    fireEvent.click(toggle);
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(screen.getByRole("button", { name: /Switch to light mode/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Switch to light mode/i }));
    expect(document.documentElement.classList.contains("dark")).toBe(false);
  });
});