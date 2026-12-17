import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { addSource, importSources, listSources } from "./api";

const exampleUrl = "https://example.org/pengadaan?tahun=2026#/daftar";
const storedSource = { id: "s1", url: exampleUrl, source_number: 19 };
const fetchMock = vi.fn<typeof fetch>();

beforeEach(() => {
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("listSources", () => {
  it("reads stored sources and preserves the full URL", async () => {
    fetchMock.mockResolvedValue(Response.json({ items: [storedSource] }));

    await expect(listSources()).resolves.toEqual([storedSource]);
    expect(fetchMock).toHaveBeenCalledWith("/api/sources", undefined);
  });

  it("rejects an unsafe link in the response", async () => {
    fetchMock.mockResolvedValue(
      Response.json({
        items: [{ ...storedSource, url: "javascript:alert(1)" }],
      }),
    );

    await expect(listSources()).rejects.toMatchObject({
      code: "invalid_response",
      message: "Respons layanan sumber tidak dapat dibaca.",
    });
  });

  it("provides a safe message when the network request fails", async () => {
    fetchMock.mockRejectedValue(new Error("internal transport details"));

    await expect(listSources()).rejects.toMatchObject({
      code: "request_failed",
      message: "Tidak dapat menghubungi layanan sumber. Coba lagi.",
    });
  });
});

describe("importSources", () => {
  it("posts without a body and returns row errors with the totals", async () => {
    const result = {
      created: 54,
      existing: 0,
      errors: [{ cell: "B34", source_number: 33, code: "invalid_url" }],
    };
    fetchMock.mockResolvedValue(Response.json(result));

    await expect(importSources()).resolves.toEqual(result);
    expect(fetchMock).toHaveBeenCalledWith("/api/sources/import", {
      method: "POST",
    });
  });

  it("discards the server's error message", async () => {
    fetchMock.mockResolvedValue(
      Response.json(
        {
          error: {
            code: "storage_unavailable",
            message: "Driver details and environment configuration",
          },
        },
        { status: 503 },
      ),
    );

    await expect(importSources()).rejects.toMatchObject({
      code: "storage_unavailable",
      message: "Penyimpanan sementara tidak tersedia.",
    });
  });
});

describe("addSource", () => {
  it.each([
    { status: 201, created: true, source_number: null },
    { status: 200, created: false, source_number: 19 },
  ])(
    "returns the stored source and created=$created for HTTP $status",
    async ({ status, created, source_number }) => {
      const source = { ...storedSource, source_number };
      fetchMock.mockResolvedValue(Response.json(source, { status }));

      await expect(addSource(exampleUrl)).resolves.toEqual({ source, created });
      expect(fetchMock).toHaveBeenCalledWith("/api/sources", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: exampleUrl }),
      });
    },
  );

  it("rejects URL credentials before making a request", async () => {
    await expect(
      addSource("https://user:password@example.org/"),
    ).rejects.toMatchObject({
      code: "invalid_url",
    });
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("maps the API's URL validation error to a safe local message", async () => {
    fetchMock.mockResolvedValue(
      Response.json(
        {
          error: {
            code: "invalid_url",
            message: "internal validation details",
          },
        },
        { status: 422 },
      ),
    );

    await expect(addSource(exampleUrl)).rejects.toMatchObject({
      code: "invalid_url",
      message: "Masukkan URL sumber HTTP atau HTTPS yang valid.",
    });
  });
});
