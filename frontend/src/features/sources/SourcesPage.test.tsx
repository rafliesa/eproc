import "@testing-library/jest-dom/vitest";
import { afterEach, describe, expect, it, vi } from "vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { SourcesPage } from "./SourcesPage";

const source = {
  id: "original",
  url: "https://example.org/portal?filter=1#/tender",
  source_number: 19,
};

function openPage(...responses: Response[]) {
  const request = vi.fn(async () => {
    const response = responses.shift();
    if (!response) throw new Error("Unexpected request");
    return response;
  });
  vi.stubGlobal("fetch", request);
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <SourcesPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return { user: userEvent.setup(), request };
}

afterEach(() => vi.unstubAllGlobals());

describe("Sumber", () => {
  it("keeps usable rows after an import with invalid cells", async () => {
    const { user } = openPage(
      Response.json({ items: [] }),
      Response.json({
        created: 1,
        existing: 0,
        errors: [{ cell: "B34", source_number: 33, code: "invalid_url" }],
      }),
      Response.json({ items: [source] }),
    );
    expect(await screen.findByText("Belum ada sumber")).toBeVisible();
    await user.click(screen.getByRole("button", { name: "Impor Excel" }));
    expect(await screen.findByText("B34")).toBeVisible();
    expect(
      await screen.findByRole("link", { name: /example.org/ }),
    ).toHaveAttribute("href", source.url);
    expect(screen.getByText("Belum diperiksa")).toBeVisible();
    await user.type(
      screen.getByRole("searchbox", { name: "Cari sumber" }),
      "unknown",
    );
    expect(screen.getByText("Tidak ada sumber yang cocok")).toBeVisible();
    await user.click(screen.getByText("Lihat semua sumber"));
    expect(screen.getByText("example.org")).toBeVisible();
  });

  it("shows the existing source even when it was excluded by the current filter", async () => {
    const { user, request } = openPage(
      Response.json({ items: [source] }),
      Response.json(source),
      Response.json({ items: [source] }),
    );
    await user.click(await screen.findByRole("link", { name: "Manual" }));
    await user.click(await screen.findByRole("button", { name: "Tambah URL" }));
    const dialog = within(screen.getByRole("dialog"));
    await user.type(dialog.getByLabelText("URL portal"), source.url);
    await user.click(dialog.getByText("Simpan sumber"));
    expect(await screen.findByText(/sudah terdaftar/)).toBeVisible();
    expect(await screen.findAllByText("example.org")).toHaveLength(1);
    expect(request).toHaveBeenNthCalledWith(
      2,
      "/api/sources",
      expect.objectContaining({ body: JSON.stringify({ url: source.url }) }),
    );
  });

  it("keeps the last known list visible on refresh failure, and offers a retry", async () => {
    const { user } = openPage(
      Response.json({ items: [source] }),
      new Response(null, { status: 503 }),
      Response.json({ items: [source] }),
    );
    await user.click(await screen.findByLabelText("Muat ulang daftar"));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Daftar terakhir tetap ditampilkan",
    );
    expect(await screen.findByText("example.org")).toBeVisible();
    await user.click(screen.getByText("Coba lagi"));
    expect(screen.queryByRole("alert")).toBeNull();
  });
});

it("shows coverage, previous success and actionable official links for a partial crawl", async () => {
  const { user } = openPage(
    Response.json({
      items: [
        {
          ...source,
          coverage: {
            status: "partial",
            checked_at: "2026-12-17T06:00:00Z",
            last_success_at: "2026-12-17T00:00:00Z",
            next_check_at: "2026-12-17T12:00:00Z",
            pages: 2,
            package_count: 12,
            list_url: "https://example.org/list",
            resume_url: "https://example.org/list?p=3",
            reason: "Halaman lanjutan tidak dapat diperiksa.",
          },
        },
      ],
    }),
  );
  await user.click(
    await screen.findByRole("button", { name: "Sebagian · example.org" }),
  );
  const dialog = within(screen.getByRole("dialog"));
  expect(dialog.getByText("2 halaman · 12 paket")).toBeVisible();
  expect(dialog.getByText(/Halaman lanjutan/)).toBeVisible();
  expect(dialog.getByText(/17 Des 2026, 07[.:]00 WIB/)).toBeVisible();
  expect(
    dialog.getByRole("link", { name: "Halaman belum selesai" }),
  ).toHaveAttribute("href", "https://example.org/list?p=3");
  expect(
    dialog.getByRole("link", { name: "Lihat tender sumber ini" }),
  ).toHaveAttribute("href", "/tenders?source_id=original");
  await user.keyboard("{Escape}");
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
});

it("connects, reports an ended session and disconnects a vendor account", async () => {
  const coverage = {
    status: "partial",
    checked_at: "2026-12-17T06:00:00Z",
    last_success_at: null,
    next_check_at: null,
    pages: 1,
    package_count: 3,
    locked_count: 2,
    list_url: null,
    resume_url: null,
    reason: null,
  };
  const list = (status?: string) =>
    Response.json({
      items: [
        {
          ...source,
          coverage,
          access: status
            ? {
                status,
                connected_at: "2026-12-17T06:00:00Z",
                expires_at: "2026-12-24T06:00:00Z",
              }
            : null,
        },
      ],
    });
  const { user, request } = openPage(
    list(),
    Response.json({ error: { code: "invalid_access" } }, { status: 422 }),
    Response.json({}),
    list("expired"),
    new Response(null, { status: 204 }),
    list(),
  );
  await user.click(
    await screen.findByRole("button", { name: "Sebagian · example.org" }),
  );
  expect(screen.getByText("2 detail paket memerlukan akun.")).toBeVisible();
  await user.click(screen.getByRole("button", { name: "Hubungkan akun" }));
  const input = screen.getByLabelText("Cookie sesi portal");
  expect(input).toHaveAttribute("type", "password");
  await user.type(input, "salah{Enter}");
  expect(await screen.findByRole("alert")).toHaveTextContent("tidak valid");
  await user.clear(input);
  await user.type(input, "sid=1{Enter}");
  expect(await screen.findByText("Sesi berakhir")).toBeVisible();
  expect(request).toHaveBeenNthCalledWith(
    3,
    "/api/sources/original/access",
    expect.objectContaining({
      method: "PUT",
      body: JSON.stringify({ cookie: "sid=1" }),
    }),
  );
  expect(screen.queryByLabelText("Cookie sesi portal")).toBeNull();
  await user.click(screen.getByRole("button", { name: "Putuskan akun" }));
  expect(await screen.findByText("Akun vendor")).toBeVisible();
});
