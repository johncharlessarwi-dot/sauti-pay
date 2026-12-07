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
  });
  it("deducts a valid simulated transfer", () => {
    expect(applyDemoTransfer(5000, 1200)).toBe(3800);
  });
  it("does not allow overdrafts", () => {
    expect(() => applyDemoTransfer(100, 200)).toThrow();
  });
});