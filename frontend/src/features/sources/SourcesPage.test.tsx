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
