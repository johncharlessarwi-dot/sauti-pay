import { describe, expect, it } from "vitest";
import { parseVoiceCommand } from "./voice-commands";

describe("parseVoiceCommand", () => {
  it.each(["check balance", "my balance", "angalia salio", "salio langu"])(
    "recognizes balance inquiry: %s", (phrase) => {
      expect(parseVoiceCommand(phrase)).toEqual({ type: "BALANCE_INQUIRY" });
    }
  );

  it.each(["transaction history", "recent transactions", "onyesha historia", "miamala yangu"])(
    "recognizes history inquiry: %s", (phrase) => {
      expect(parseVoiceCommand(phrase)).toEqual({ type: "TRANSACTION_HISTORY" });
    }
  );

  it("normalizes case, punctuation, and repeated whitespace", () => {
    expect(parseVoiceCommand("  ANGALIA   SALIO! ")).toEqual({ type: "BALANCE_INQUIRY" });
  });

  it("does not interpret an unknown command as a transaction action", () => {
    expect(parseVoiceCommand("send money to Asha")).toEqual({
      type: "UNKNOWN",
      original: "send money to Asha"
    });
  });

  it("safely handles empty input", () => {
    expect(parseVoiceCommand("   ")).toEqual({ type: "UNKNOWN", original: "   " });
  });
});
