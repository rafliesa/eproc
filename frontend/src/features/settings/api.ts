import { z } from "zod";
import { apiFetch } from "@/lib/http";

const count = z.int().nonnegative();
const schema = z.object({
  provider: z.string().nullable(),
  model: z.string().nullable(),
  external: z.boolean(),
  problem: z
    .enum([
      "disabled",
      "unknown_provider",
      "missing_key",
      "missing_price",
      "missing_budget",
      "budget",
      "quota",
      "auth",
      "transient",
    ])
    .nullable(),
  month_start: z.string(),
  budget_idr: z.number(),
  spent_idr: z.number(),
  estimated_idr: z.number(),
  calls: count,
  pending: count,
  private: count,
  failed: count,
  done: count,
  profile_version: z.int(),
  services: z.array(
    z.object({ id: z.string(), name: z.string(), text: z.string() }),
  ),
});
export type AIStatus = z.infer<typeof schema>;

export async function getAIStatus(): Promise<AIStatus> {
  const response = await apiFetch("/api/ai").catch(() => null);
  const parsed = schema.safeParse(
    response?.ok ? await response.json().catch(() => undefined) : undefined,
  );
  if (!parsed.success)
    throw new Error("Status analisis belum dapat dimuat. Coba lagi.");
  return parsed.data;
}
