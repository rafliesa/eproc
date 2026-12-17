import { z } from "zod";
import { apiFetch } from "@/lib/http";

const invalidUrlMessage = "Masukkan URL sumber HTTP atau HTTPS yang valid.";

export const sourceUrlSchema = z
  .string()
  .trim()
  .refine((value) => {
    const authority = /^https?:\/\/([^/?#]+)/i.exec(value)?.[1];
    if (!authority || /[@%]/.test(authority) || /[\s\\\p{Cc}]/u.test(value)) {
      return false;
    }

    try {
      const url = new URL(value);
      return (
        Boolean(url.hostname) && url.port !== "0" && !authority.endsWith(":")
      );
    } catch {
      return false;
    }
  }, invalidUrlMessage);

const coverageSchema = z.object({
  status: z.enum([
    "unscheduled",
    "queued",
    "running",
    "complete",
    "partial",
    "failed",
    "access_required",
  ]),
  checked_at: z.string().nullable(),
  last_success_at: z.string().nullable(),
  next_check_at: z.string().nullable(),
  reason: z.string().nullable(),
  pages: z.int().nonnegative(),
  package_count: z.int().nonnegative(),
  locked_count: z.int().nonnegative().default(0),
  list_url: sourceUrlSchema.nullable(),
  resume_url: sourceUrlSchema.nullable(),
});

const accessSchema = z.object({
  status: z.enum(["connected", "expired", "verification_required"]),
  connected_at: z.string(),
  expires_at: z.string(),
});

const sourceSchema = z.object({
  access: accessSchema.nullish(),
  coverage: coverageSchema.optional(),
  id: z.string().min(1),
  url: sourceUrlSchema,
  source_number: z.int().nullable(),
});

const sourceListSchema = z.object({
  items: z.array(sourceSchema),
});

const importResultSchema = z.object({
  created: z.int().nonnegative(),
  existing: z.int().nonnegative(),
  errors: z.array(
    z.object({
      cell: z.string().regex(/^[A-Z]+[1-9]\d*$/),
      source_number: z.int().nullable(),
      code: z.literal("invalid_url"),
    }),
  ),
});

const errorResponseSchema = z.object({
  error: z.object({ code: z.string() }),
});

export type Source = z.infer<typeof sourceSchema>;
export type ImportResult = z.infer<typeof importResultSchema>;

const errorMessages = {
  invalid_url: invalidUrlMessage,
  storage_unavailable: "Penyimpanan sementara tidak tersedia.",
  invalid_response: "Respons layanan sumber tidak dapat dibaca.",
  request_failed: "Tidak dapat menghubungi layanan sumber. Coba lagi.",
};

export class SourceApiError extends Error {
  constructor(readonly code: keyof typeof errorMessages) {
    super(errorMessages[code]);
    this.name = "SourceApiError";
  }
}

async function request<T>(
  path: string,
  schema: z.ZodType<T>,
  expectedStatuses: readonly number[],
  init?: RequestInit,
): Promise<{ data: T; status: number }> {
  let response: Response;
  try {
    response = await apiFetch(path, init);
  } catch {
    throw new SourceApiError("request_failed");
  }

  const payload: unknown = await response.json().catch(() => undefined);
  if (!response.ok) {
    const error = errorResponseSchema.safeParse(payload);
    if (response.status === 422 && error.data?.error.code === "invalid_url") {
      throw new SourceApiError("invalid_url");
    }
    if (response.status === 503) {
      throw new SourceApiError("storage_unavailable");
    }
    throw new SourceApiError("request_failed");
  }

  const result = schema.safeParse(payload);
  if (!expectedStatuses.includes(response.status) || !result.success) {
    throw new SourceApiError("invalid_response");
  }

  return { data: result.data, status: response.status };
}

export async function listSources(): Promise<Source[]> {
  const { data } = await request("/api/sources", sourceListSchema, [200]);
  return data.items;
}

export async function importSources(): Promise<ImportResult> {
  const { data } = await request(
    "/api/sources/import",
    importResultSchema,
    [200],
    {
      method: "POST",
    },
  );
  return data;
}

export async function addSource(
  url: string,
): Promise<{ source: Source; created: boolean }> {
  const input = sourceUrlSchema.safeParse(url);
  if (!input.success) {
    throw new SourceApiError("invalid_url");
  }

  const { data, status } = await request(
    "/api/sources",
    sourceSchema,
    [200, 201],
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url: input.data }),
    },
  );
  return { source: data, created: status === 201 };
}

const accessErrors: Record<string, string> = {
  invalid_access: "Cookie sesi tidak valid. Salin seluruh nilai header Cookie.",
  insecure_portal: "Akun hanya dapat dihubungkan ke portal HTTPS.",
  vault_unavailable:
    "Penyimpanan sesi belum dikonfigurasi. Tetapkan PORTAL_SESSION_KEY di server.",
};

async function changeAccess(id: string, init: RequestInit, failure: string) {
  const response = await apiFetch(
    `/api/sources/${encodeURIComponent(id)}/access`,
    init,
  ).catch(() => undefined);
  if (response?.ok) return;
  const error = errorResponseSchema.safeParse(
    await response?.json().catch(() => undefined),
  );
  throw new Error(accessErrors[error.data?.error.code ?? ""] ?? failure);
}

export function connectAccess(id: string, cookie: string) {
  return changeAccess(
    id,
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ cookie }),
    },
    "Akun belum terhubung. Coba lagi.",
  );
}

export function disconnectAccess(id: string) {
  return changeAccess(
    id,
    { method: "DELETE" },
    "Akun belum terputus. Coba lagi.",
  );
}
