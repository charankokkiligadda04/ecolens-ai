import "@testing-library/jest-dom";

// Mock ResizeObserver for Recharts in jsdom
globalThis.ResizeObserver = class {
  observe() {}
  unobserve() {}
  disconnect() {}
};
