import "@testing-library/jest-dom/vitest";
import { afterEach, expect, it, vi } from "vitest";
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
} from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { apiFetch } from "@/lib/http";
import { signOut } from "./api";
import { SessionGate } from "./SessionGate";

afterEach(() => vi.unstubAllGlobals());

function Secret() {
  const { data, refetch } = useQuery({
    queryKey: ["tenders"],
    queryFn: async () => (await apiFetch("/api/tenders")).text(),
  });
  return (
    <>
      <p>{data}</p>
      <button onClick={() => void refetch()}>Muat ulang</button>
      <button onClick={() => void signOut()}>Keluar</button>
    </>
  );
}

function open(...statuses: Array<number | string>) {
  const request = vi.fn(async () => {
    const next = statuses.shift();
    if (next === undefined) throw new Error("Unexpected request");
    return typeof next === "string"
      ? new Response(next)
      : new Response(null, { status: next });
  });
  vi.stubGlobal("fetch", request);
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  render(
    <QueryClientProvider client={client}>
      <SessionGate>
        <Secret />
      </SessionGate>
    </QueryClientProvider>,
  );
  return { user: userEvent.setup(), request, client };
}

it("signs in after a wrong password, then hides data when the session ends", async () => {
  const { user, client } = open(401, 401, 204, "Paket internal", 401);
  await user.type(await screen.findByLabelText("Kata sandi"), "salah{Enter}");
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Kata sandi tidak sesuai.",
  );
  expect(screen.queryByText("Paket internal")).toBeNull();
  await user.type(screen.getByLabelText("Kata sandi"), "benar{Enter}");
  expect(await screen.findByText("Paket internal")).toBeVisible();

  await user.click(screen.getByText("Muat ulang"));
  expect(await screen.findByLabelText("Kata sandi")).toBeVisible();
  expect(screen.queryByText("Paket internal")).toBeNull();
  expect(client.getQueryData(["tenders"])).toBeUndefined();
});

it("signs out only after the server has closed the session", async () => {
  const { user, request } = open(204, "Paket internal", 204);
  await screen.findByText("Paket internal");
  await user.click(screen.getByText("Keluar"));
  expect(await screen.findByRole("button", { name: "Masuk" })).toBeVisible();
  expect(request).toHaveBeenLastCalledWith(
    "/api/session",
    expect.objectContaining({ method: "DELETE" }),
  );
});

it("offers a retry when the service is down", async () => {
  const { user } = open(503, 401);
  await user.click(await screen.findByRole("button", { name: "Coba lagi" }));
  expect(await screen.findByLabelText("Kata sandi")).toBeVisible();
});
