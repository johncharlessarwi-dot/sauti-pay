export type DemoTransaction = {
  id: string;
  kind: "credit" | "debit";
  amount: number;
  description: string;
  createdAt: string;
};

export function formatTzs(amount: number): string {
  if (!Number.isFinite(amount) || amount < 0) throw new Error("Amount must be a finite non-negative number");
  return new Intl.NumberFormat("en-TZ", {
    style: "currency", currency: "TZS", maximumFractionDigits: 0
  }).format(amount);
}

export function validateDemoTransfer(recipient: string, amount: number): string | null {
  const normalizedRecipient = recipient.trim().replace(/\\s+/g, " ");
  if (!normalizedRecipient) return "Enter a recipient name.";
  if (normalizedRecipient.length > 80) return "Recipient name must be 80 characters or fewer.";
  if (/[\\u0000-\\u001f\\u007f]/.test(normalizedRecipient)) return "Recipient name contains unsupported characters.";
  if (!Number.isSafeInteger(amount) || amount <= 0) return "Enter a whole-number amount greater than zero.";
  if (amount > 1_000_000) return "Demo transfers are limited to TSh 1,000,000.";
  return null;
}

export function applyDemoTransfer(balance: number, amount: number): number {
  if (!Number.isFinite(balance) || balance < 0) throw new Error("Invalid demo balance");
  if (!Number.isFinite(amount) || amount <= 0 || amount > balance) throw new Error("Invalid demo transfer amount");
  return balance - amount;
}