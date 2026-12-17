import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { KeyRound } from "lucide-react";
import { dateLabel } from "../tenders/format";
import { connectAccess, disconnectAccess, type Source } from "./api";

const states = {
  connected: "Akun terhubung",
  expired: "Sesi berakhir",
  verification_required: "Portal meminta verifikasi",
};

export function VendorAccess({ source }: { source: Source }) {
  const client = useQueryClient();
  const [editing, setEditing] = useState(false);
  const access = source.access;
  const connected = access?.status === "connected";
  const refresh = () => client.invalidateQueries({ queryKey: ["sources"] });
  const connect = useMutation({
    mutationFn: (cookie: string) => connectAccess(source.id, cookie),
    // Do not keep the submitted cookie in the mutation cache.
    gcTime: 0,
    onSuccess: async () => {
      await refresh();
      setEditing(false);
      connect.reset();
    },
  });
  const disconnect = useMutation({
    mutationFn: () => disconnectAccess(source.id),
    onSuccess: refresh,
  });
  const pending = connect.isPending || disconnect.isPending;
  const error = connect.error ?? disconnect.error;

  return (
    <section className="vendor-access" aria-labelledby="vendor-access-title">
      <h3 id="vendor-access-title">
        <KeyRound size={15} />
        {access ? states[access.status] : "Akun vendor"}
      </h3>
      <p>
        {connected
          ? `Dipakai hanya untuk halaman terkunci. Berakhir paling lambat ${dateLabel(access.expires_at)}.`
          : access
            ? "Selesaikan login di portal resmi, lalu hubungkan ulang sesinya. Data terakhir tetap tersimpan."
            : "Hubungkan sesi akun perusahaan untuk membaca bagian yang terkunci."}
      </p>
      {editing && (
        <form
          onSubmit={(event) => {
            event.preventDefault();
            connect.mutate(
              String(new FormData(event.currentTarget).get("cookie")),
            );
          }}
        >
          <ol>
            <li>Masuk di portal resmi memakai akun perusahaan.</li>
            <li>
              Buka alat pengembang browser, tab Network, lalu muat ulang
              halaman.
            </li>
            <li>Salin nilai header Cookie dari permintaan ke portal itu.</li>
          </ol>
          <label htmlFor="portal-cookie">Cookie sesi portal</label>
          <input
            id="portal-cookie"
            name="cookie"
            type="password"
            autoComplete="off"
            required
            disabled={pending}
            aria-invalid={!!connect.error}
            aria-describedby={error ? "portal-cookie-error" : undefined}
          />
          <p>Jangan memasukkan kata sandi akun. Cookie disimpan terenkripsi.</p>
          <div className="actions">
            <button
              type="button"
              className="secondary"
              disabled={pending}
              onClick={() => {
                connect.reset();
                setEditing(false);
              }}
            >
              Batal
            </button>
            <button className="primary" disabled={pending}>
              {connect.isPending ? "Menghubungkan…" : "Simpan sesi"}
            </button>
          </div>
        </form>
      )}
      {error && (
        <p role="alert" id="portal-cookie-error" className="vendor-error">
          {error.message}
        </p>
      )}
      {!editing && (
        <div className="actions">
          <button
            type="button"
            className="secondary"
            disabled={pending}
            onClick={() => {
              disconnect.reset();
              setEditing(true);
            }}
          >
            {access ? "Hubungkan ulang" : "Hubungkan akun"}
          </button>
          {access && (
            <button
              type="button"
              className="secondary"
              disabled={pending}
              onClick={() => disconnect.mutate()}
            >
              {disconnect.isPending ? "Memutuskan…" : "Putuskan akun"}
            </button>
          )}
        </div>
      )}
    </section>
  );
}
