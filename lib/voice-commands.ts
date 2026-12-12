export type VoiceIntent =
  | { type: "BALANCE_INQUIRY" }
  | { type: "TRANSACTION_HISTORY" }
  | { type: "UNKNOWN"; original: string };

const BALANCE_TERMS = ["balance", "check balance", "my balance", "salio", "angalia salio", "salio langu"];
const HISTORY_TERMS = ["history", "transaction history", "recent transactions", "historia", "onyesha historia", "miamala yangu"];

function normalizeCommand(input: string): string {
  return input
    .normalize("NFKC")
    .toLocaleLowerCase()
    .replace(/[.,!?;:]+/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

/** Maps supported English and Kiswahili phrases to safe, read-only intents. */
export function parseVoiceCommand(input: string): VoiceIntent {
  const normalized = normalizeCommand(input);
  if (!normalized) return { type: "UNKNOWN", original: input };
  if (BALANCE_TERMS.includes(normalized)) return { type: "BALANCE_INQUIRY" };
  if (HISTORY_TERMS.includes(normalized)) return { type: "TRANSACTION_HISTORY" };
  return { type: "UNKNOWN", original: input };
}
