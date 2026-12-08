// Must match the TransactionCategory enum in the backend.
export const CATEGORIES = [
  "rent",
  "emi",
  "groceries",
  "utilities",
  "food_delivery",
  "shopping",
  "entertainment",
  "transfer",
  "income",
  "other",
];

export function categoryLabel(value) {
  const text = value.replace(/_/g, " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

// The API sends money as strings like "184.00". Adding floats drifts
// (0.1 + 0.2), so totals are added as whole paise (cents) instead.
export function toCents(amountString) {
  return Math.round(parseFloat(amountString) * 100);
}

const inr = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" });
export function formatMoney(cents) {
  return inr.format(cents / 100);
}

// "2026-09-03" -> "03 Sept 2026". Built from parts so the timezone can't shift the day.
export function formatDate(iso) {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

// "q74679871@ybl(sapna super market" -> "sapna super market"
export function merchantLabel(normalized) {
  const match = normalized.match(/\(([^)]+)/);
  return match ? match[1] : normalized;
}
