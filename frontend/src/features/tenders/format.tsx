import { states, type Tender } from "./api";
export function money(value?: number | null, currency = "IDR") {
  if (value == null) return "Belum diketahui";
  return new Intl.NumberFormat("id-ID", {
    style: "currency",
    currency,
    maximumFractionDigits: 0,
  }).format(value);
}
export function dateLabel(input?: string | null) {
  if (!input) return "Belum diketahui";
  const withTime = input.includes("T");
  const parsed = new Date(input);
  if (Number.isNaN(parsed.getTime())) return "Perlu diperiksa";
  const date = parsed.toLocaleDateString("id-ID", {
    year: "numeric",
    month: "short",
    day: "numeric",
    timeZone: "Asia/Jakarta",
  });
  return withTime
    ? date +
        ", " +
        parsed.toLocaleTimeString("id-ID", {
          hour: "2-digit",
          minute: "2-digit",
          hour12: false,
          timeZone: "Asia/Jakarta",
        }) +
        " WIB"
    : date;
}
export function RegistrationBadge({
  status,
}: {
  status: Tender["registration_status"];
}) {
  return <span className={"registration " + status}>{states[status]}</span>;
}
