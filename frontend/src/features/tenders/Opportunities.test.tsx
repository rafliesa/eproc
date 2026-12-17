import "@testing-library/jest-dom/vitest";
import { afterEach, expect, it, vi } from "vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import SettingsPage from "../settings/SettingsPage";
import OpportunitiesPage from "./OpportunitiesPage";
import TenderPage from "./TenderPage";

const at = "2026-12-17T04:00:00Z";
const tender = {
  id: "t",
  title: "Papan nama cabang",
  source_id: "s",
  source_url: "https://example.org/",
  official_url: "https://example.org/a",
  source_status: "Pengumuman",
  registration_status: "open",
  status_reason: "Terbuka.",
  registration_end: "2026-12-24",
  checked_at: at,
  observed_at: at,
  check_status: "complete",
  is_sample: false,
};
const done = {
  status: "done",
  local_only: false,
  level: "high",
  reason: "Sesuai layanan papan nama.",
  evidence: ["Papan nama cabang", "Identitas visual: papan nama"],
  unknowns: ["Bahan belum tercantum"],
  assessed_at: at,
  simulated: true,
};

function open(path: string, reply: (url: URL, init?: RequestInit) => Response) {
  const request = vi.fn(async (input: string, init?: RequestInit) =>
    reply(new URL(input, "http://localhost"), init),
  );
  vi.stubGlobal("fetch", request);
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/peluang" element={<OpportunitiesPage />} />
          <Route path="/pengaturan" element={<SettingsPage />} />
          <Route path="/tenders/:id" element={<TenderPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return { user: userEvent.setup(), request };
}

afterEach(() => vi.unstubAllGlobals());

it("separates open tenders from unclear schedules and keeps one failure local", async () => {
  open("/peluang", (url) => {
    expect(url.searchParams.get("sort")).toBe("relevance");
    if (url.searchParams.get("status") === "unknown")
      return new Response(null, { status: 503 });
    return Response.json({
      items: [{ ...tender, analysis: done }],
      total: 12,
      page: 1,
      page_size: 10,
      sources: [],
    });
  });
  const table = within(
    await screen.findByRole("table", { name: "Pendaftaran terbuka" }),
  );
  expect(table.getByText("Tinggi")).toBeVisible();
  expect(await screen.findByRole("alert")).toBeVisible();
  expect(screen.getByRole("link", { name: "Lihat semua" })).toHaveAttribute(
    "href",
    "/tenders?status=open&sort=relevance",
  );
});

it("explains an assessment and asks for a new one only on request", async () => {
  let analysis: object = done;
  const { user, request } = open("/tenders/t", (_, init) => {
    if (init?.method === "POST") {
      analysis = { status: "pending", local_only: false };
      return new Response("null", { status: 202 });
    }
    return Response.json({
      ...tender,
      analysis,
      check_count: 1,
      versions: [{ ...tender, id: "v" }],
    });
  });
  expect(await screen.findByText(done.reason)).toBeVisible();
  expect(screen.getByText("Simulasi")).toBeVisible();
  expect(screen.getByText("Bahan belum tercantum")).toBeVisible();
  expect(screen.getByText(/Kualifikasi perusahaan belum/)).toBeVisible();
  expect(request).toHaveBeenCalledTimes(1);
  await user.click(screen.getByRole("button", { name: "Nilai ulang" }));
  expect(await screen.findByText("Belum dinilai")).toBeVisible();
  expect(screen.getByText(/Menunggu dinilai/)).toBeVisible();
});

it("shows spending, the reached limit and what still works", async () => {
  open("/pengaturan", () =>
    Response.json({
      provider: "deepseek",
      model: "deepseek-flash",
      external: true,
      problem: "budget",
      month_start: at,
      budget_idr: 50000,
      spent_idr: 49990.5,
      estimated_idr: 13,
      calls: 900,
      pending: 4,
      private: 2,
      failed: 1,
      done: 880,
      profile_version: 1,
      services: [{ id: "p1", name: "Identitas visual", text: "Neon box" }],
    }),
  );
  await screen.findByText("Neon box");
  expect(screen.getByRole("status")).toHaveTextContent(
    /Batas biaya bulan ini tercapai.*tetap berjalan/,
  );
  expect(screen.getByText(/49\.991 dari Rp.*50\.000/)).toBeVisible();
  expect(screen.getByText("2 paket dari akun vendor")).toBeVisible();
});
