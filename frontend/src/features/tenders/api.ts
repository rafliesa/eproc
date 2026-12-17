import { z } from "zod";
import { apiFetch } from "@/lib/http";
import { sourceUrlSchema } from "../sources/api";

const text = z.string().nullish();
const amount = z.number().int().nonnegative().nullish();
const data = z.object({
  links: z
    .array(
      z.object({
        kind: z.enum(["kak", "attachment", "schedule"]),
        title: z.string(),
        url: sourceUrlSchema,
        text,
      }),
    )
    .default([]),
  code: text,
  title: z.string(),
  organizer: text,
  location: text,
  category: text,
  description: text,
  method: text,
  requirements: text,
  currency: text,
  hps: amount,
  budget: amount,
  official_url: sourceUrlSchema,
  source_status: z.string(),
  detail_stage: text,
  detail_status: text,
  published_at: text,
  registration_start: text,
  registration_end: text,
  offer_end: text,
  evidence: z.record(z.string(), z.string()).default({}),
});
export const states = {
  open: "Terbuka",
  upcoming: "Belum dibuka",
  closed: "Tutup",
  cancelled: "Dibatalkan",
  unknown: "Perlu diperiksa",
};
const analysis = z.object({
  status: z.enum(["pending", "done", "failed"]),
  local_only: z.boolean(),
  level: z.enum(["high", "medium", "low", "unknown"]).nullish(),
  reason: text,
  evidence: z.array(z.string()).default([]),
  unknowns: z.array(z.string()).default([]),
  assessed_at: text,
  simulated: z.boolean().default(false),
});
const item = data.extend({
  analysis: analysis.nullish(),
  id: z.string(),
  source_id: z.string(),
  source_url: sourceUrlSchema,
  is_sample: z.boolean(),
  registration_status: z.enum([
    "open",
    "upcoming",
    "closed",
    "cancelled",
    "unknown",
  ]),
  status_reason: z.string(),
  checked_at: z.string(),
  check_reason: text,
  observed_at: z.string(),
  check_status: z.enum(["complete", "partial", "failed", "access_required"]),
});
const list = z.object({
  items: z.array(item),
  total: z.number(),
  page: z.number(),
  page_size: z.number(),
  sources: z.array(
    z.object({
      id: z.string(),
      url: sourceUrlSchema,
      checked_at: text,
      check_status: text,
      check_reason: text,
      is_sample: z.boolean().optional(),
    }),
  ),
});
const detail = item.extend({
  versions: z.array(data.extend({ id: z.string(), observed_at: z.string() })),
  check_count: z.number(),
});
export type Tender = z.infer<typeof item>;
export type TenderDetail = z.infer<typeof detail>;
export type TenderList = z.infer<typeof list>;

async function read<T>(path: string, schema: z.ZodType<T>): Promise<T> {
  const result = await apiFetch(path).catch(() => null);
  if (result?.status === 404) throw new Error("Tender tidak ditemukan.");
  if (result?.status === 422)
    throw new Error("Filter tidak valid. Periksa kembali nilai pencarian.");
  if (!result?.ok)
    throw new Error("Data tender belum dapat dimuat. Coba lagi.");
  const parsed = schema.safeParse(await result.json().catch(() => undefined));
  if (!parsed.success) throw new Error("Format data tender tidak sesuai.");
  return parsed.data;
}
export function listTenders(params: URLSearchParams) {
  return read("/api/tenders?" + params.toString(), list);
}
export function getTender(id: string) {
  return read("/api/tenders/" + encodeURIComponent(id), detail);
}
export async function assessAgain(id: string) {
  const result = await apiFetch(
    "/api/tenders/" + encodeURIComponent(id) + "/analysis",
    { method: "POST" },
  ).catch(() => null);
  if (!result?.ok)
    throw new Error("Penilaian ulang belum dapat diminta. Coba lagi.");
}
