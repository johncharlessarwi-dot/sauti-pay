import { describe, expect, it } from "vitest";
import { applyDemoTransfer, formatTzs, validateDemoTransfer } from "./transactions";

describe("SAUTI PAY demo transaction helpers", () => {
  it("formats Tanzanian shillings", () => {
    expect(formatTzs(12000)).toContain("12,000");
  });
  it("rejects missing recipients and invalid amounts", () => {
    expect(validateDemoTransfer("", 100)).toBeTruthy();
    expect(validateDemoTransfer("Asha", 0)).toBeTruthy();
    expect(validateDemoTransfer("Asha", 100)).toBeNull();
    expect(validateDemoTransfer("Asha", 100.5)).toBeTruthy();
    expect(validateDemoTransfer("Asha", 1_000_001)).toBeTruthy();
    expect(validateDemoTransfer("   ", 100)).toBeTruthy();
    expect(validateDemoTransfer("A".repeat(81), 100)).toBeTruthy();
  });
  it("deducts a valid simulated transfer", () => {
    expect(applyDemoTransfer(5000, 1200)).toBe(3800);
  });
  it("does not allow overdrafts", () => {
    expect(() => applyDemoTransfer(100, 200)).toThrow();
  });
});