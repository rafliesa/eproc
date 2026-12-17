import "@testing-library/jest-dom/vitest";
import { afterEach, expect, it, vi } from "vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import TenderPage from "./TenderPage";
import { dateLabel } from "./format";

afterEach(() => vi.unstubAllGlobals());

function page(response: Response) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => response),
  );
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={["/tenders/1?q=proyek&page=2"]}>
        <Routes>
          <Route path="/tenders/:id" element={<TenderPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}
it("keeps precision for date-only values and renders UTC as WIB", () => {
  expect(dateLabel("2026-12-16")).toBe("16 Des 2026");
  expect(dateLabel("2026-12-16T17:15:00Z")).toMatch(
    /17 Des 2026, 00[.:]15 WIB/,
  );
});
it("preserves the original list state and shows evidence of a changed deadline", async () => {
  const data = {
    title: "Papan gedung",
    source_status: "Proses",
    detail_stage: "Selesai",
    official_url: "https://example.org/detail",
    registration_end: "2026-12-16",
    observed_at: "2026-12-12T10:00:00Z",
  };
  page(
    Response.json({
      ...data,
      id: "1",
      source_id: "s",
      source_url: "https://example.org/",
      links: [
        {
          kind: "kak",
          title: "KAK Pengadaan",
          url: "https://example.org/kak.pdf",
          text: "Huruf timbul",
        },
      ],
      is_sample: false,
      registration_status: "closed",
      status_reason: "Pendaftaran telah selesai.",
      checked_at: "2026-12-14T11:00:00Z",
      check_status: "failed",
      check_count: 3,
      versions: [
        { ...data, id: "2" },
        { ...data, id: "1", registration_end: "2026-12-12" },
      ],
    }),
  );
  expect(await screen.findByText("Papan gedung")).toBeVisible();
  expect(screen.getByText("Pemeriksaan terakhir gagal")).toBeVisible();
  expect(screen.getByText("Selesai")).toBeVisible();
  expect(screen.getByRole("link", { name: "KAK Pengadaan" })).toHaveAttribute(
    "href",
    "https://example.org/kak.pdf",
  );
  expect(screen.getByText("Huruf timbul")).toBeInTheDocument();
  expect(screen.getByText("Tutup")).toBeVisible();
  expect(screen.getByText(/12 Des 2026 → 16 Des 2026/)).toBeVisible();
  expect(screen.getByText("Buka portal resmi")).toHaveAttribute(
    "href",
    data.official_url,
  );
  expect(screen.getByText("Kembali ke semua tender")).toHaveAttribute(
    "href",
    "/tenders?q=proyek&page=2",
  );
});
it("rejects missing packages without inventing details", async () => {
  page(new Response(null, { status: 404 }));
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Tender tidak ditemukan",
  );
});
