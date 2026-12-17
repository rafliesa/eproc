import "@testing-library/jest-dom/vitest";
import { afterEach, expect, it, vi } from "vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  Link,
  MemoryRouter,
  Route,
  Routes,
  useLocation,
} from "react-router-dom";
import TendersPage from "./TendersPage";

const checkedAt = "2026-12-17T04:00:00Z";
const source = {
  id: "source-1",
  url: "https://example.org/pengadaan",
  check_status: "partial",
  checked_at: checkedAt,
  is_sample: true,
};
const item = {
  id: "sample-1",
  title: "Pengadaan peralatan laboratorium",
  organizer: "Universitas Contoh",
  code: "LAB-001",
  registration_status: "open",
  registration_end: "2026-12-24",
  hps: null,
  status_reason: "Pendaftaran dibuka.",
  source_status: "Pengumuman",
  official_url: `${source.url}/LAB-001`,
  source_url: source.url,
  source_id: source.id,
  checked_at: checkedAt,
  observed_at: checkedAt,
  check_status: "partial",
  is_sample: true,
};

function DetailReturnLink() {
  const { search } = useLocation();
  return <Link to={{ pathname: "/tenders", search }}>Kembali ke daftar</Link>;
}

function openPage(path: string, reply: (params: URLSearchParams) => Response) {
  const request = vi.fn(async (input: string) =>
    reply(new URL(input, "http://localhost").searchParams),
  );
  vi.stubGlobal("fetch", request);
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/tenders" element={<TendersPage />} />
          <Route path="/tenders/:id" element={<DetailReturnLink />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return { user: userEvent.setup(), request };
}

afterEach(() => vi.unstubAllGlobals());

it("keeps the search, filters, sort and page in the detail and return links", async () => {
  const { user, request } = openPage("/tenders?q=alat", (params) =>
    Response.json({
      items: [item],
      total: 11,
      page: Number(params.get("page") ?? 1),
      page_size: 10,
      sources: [source],
    }),
  );
  const table = await screen.findByRole("table", { name: "Daftar tender" });
  for (const value of [
    "Contoh",
    "Belum dinilai",
    "Belum diketahui",
    "Terbuka",
    "Pemeriksaan parsial",
    "24 Des 2026",
    "example.org",
    "Universitas Contoh",
    "LAB-001",
  ]) {
    expect(within(table).getByText(value)).toBeVisible();
  }

  const filters = within(screen.getByRole("form", { name: "Filter tender" }));
  await user.selectOptions(
    filters.getByLabelText("Status pendaftaran"),
    "open",
  );
  await user.selectOptions(filters.getByLabelText("Sumber"), source.id);
  await user.type(filters.getByLabelText("Penyelenggara"), "Universitas");
  await user.type(filters.getByLabelText("Lokasi"), "Malang");
  await user.type(filters.getByLabelText("HPS minimum"), "100");
  await user.type(filters.getByLabelText("HPS maksimum"), "1000");
  await user.click(filters.getByRole("button", { name: "Terapkan filter" }));
  await user.selectOptions(screen.getByLabelText("Urutkan"), "newest");
  await user.click(
    await screen.findByRole("link", { name: "Halaman berikutnya" }),
  );

  const link = await screen.findByRole("link", { name: item.title });
  const detail = new URL(link.getAttribute("href")!, "http://localhost");
  expect(detail.pathname).toBe(`/tenders/${item.id}`);
  expect(Object.fromEntries(detail.searchParams)).toEqual({
    q: "alat",
    status: "open",
    source_id: source.id,
    organizer: "Universitas",
    location: "Malang",
    min_hps: "100",
    max_hps: "1000",
    sort: "newest",
    page: "2",
  });
  expect(request).toHaveBeenLastCalledWith(
    expect.stringMatching(/page=2&page_size=10/),
  );
  await user.click(link);
  await user.click(screen.getByRole("link", { name: "Kembali ke daftar" }));
  expect(screen.getByLabelText("Penyelenggara")).toHaveValue("Universitas");
  expect(screen.getByLabelText("Sumber")).toHaveValue(source.id);
  expect(screen.getByLabelText("Urutkan")).toHaveValue("newest");
  expect(await screen.findByText("2 / 2")).toBeVisible();
  expect(screen.getByRole("searchbox")).toHaveValue("alat");
});

it("keeps the previous data visible after refresh fails and can retry", async () => {
  let attempts = 0;
  const { user } = openPage("/tenders", () => {
    attempts++;
    if (attempts === 2) return new Response(null, { status: 503 });
    return Response.json({
      items: [item],
      total: 1,
      page: 1,
      page_size: 10,
      sources: [source],
    });
  });
  await screen.findByRole("link", { name: item.title });
  await user.click(screen.getByRole("button", { name: "Muat ulang daftar" }));
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Daftar terakhir tetap ditampilkan",
  );
  expect(screen.getByRole("link", { name: item.title })).toBeVisible();
  await user.click(screen.getByRole("button", { name: "Coba lagi" }));
  await waitFor(() =>
    expect(screen.queryByRole("alert")).not.toBeInTheDocument(),
  );
});

it("distinguishes filtered results from an empty catalog and shows failed sources with no packages", async () => {
  const { user } = openPage("/tenders?q=lain", () =>
    Response.json({
      items: [],
      total: 0,
      page: 1,
      page_size: 10,
      sources: [{ ...source, check_status: "failed" }],
    }),
  );
  expect(await screen.findByText("Tidak ada tender yang cocok")).toBeVisible();
  expect(
    screen.getByText(
      "Pemeriksaan gagal (1). Cocokkan jadwal dengan portal resmi.",
    ),
  ).toBeVisible();
  await user.click(screen.getByRole("button", { name: "Hapus filter" }));
  expect(await screen.findByText("Belum ada tender")).toBeVisible();
  expect(screen.getByText("make demo")).toBeVisible();
});
