import { useQuery } from "@tanstack/react-query";
import { AlertCircle, Briefcase, Sparkles } from "lucide-react";
import { Workspace } from "@/components/Workspace";
import { money } from "../tenders/format";
import { getAIStatus, type AIStatus } from "./api";
import "./settings.css";

const problems: Record<NonNullable<AIStatus["problem"]>, string> = {
  disabled: "Analisis tidak aktif. Tetapkan AI_PROVIDER di server.",
  unknown_provider: "Nilai AI_PROVIDER tidak dikenal.",
  missing_key: "Kunci API belum dipasang di server.",
  missing_price: "Tarif atau kurs belum lengkap sehingga biaya tidak terukur.",
  missing_budget: "Batas biaya bulanan belum ditetapkan.",
  budget: "Batas biaya bulan ini tercapai. Antrean berlanjut bulan depan.",
  quota: "Saldo penyedia habis. Antrean berlanjut setelah saldo diisi.",
  auth: "Penyedia menolak kunci API. Periksa konfigurasi server.",
  transient: "Penyedia belum merespons. Percobaan ulang sudah dijadwalkan.",
};

function Analysis({ status }: { status: AIStatus }) {
  const used = status.budget_idr
    ? Math.min(100, (status.spent_idr / status.budget_idr) * 100)
    : 0;
  return (
    <>
      <section className="panel setting">
        <h2>
          <Sparkles size={18} />
          Analisis relevansi
        </h2>
        {status.problem && (
          <div className="notice warning" role="status">
            <AlertCircle />
            <div>
              {problems[status.problem]}
              <p>Pengambilan, pencarian dan detail tender tetap berjalan.</p>
            </div>
          </div>
        )}
        <dl>
          <div>
            <dt>Penyedia</dt>
            <dd>
              {status.provider === "simulation"
                ? "Simulasi lokal tanpa biaya"
                : status.provider
                  ? `${status.provider} · ${status.model}`
                  : "Belum aktif"}
            </dd>
          </div>
          <div>
            <dt>Biaya bulan ini</dt>
            <dd>
              {money(status.spent_idr)}
              {status.budget_idr > 0 && ` dari ${money(status.budget_idr)}`}
            </dd>
          </div>
          {status.budget_idr > 0 && (
            <progress
              max={100}
              value={used}
              aria-label="Pemakaian anggaran bulan ini"
            />
          )}
          {status.estimated_idr > 0 && (
            <div>
              <dt>Termasuk perkiraan</dt>
              <dd>{money(status.estimated_idr)}</dd>
            </div>
          )}
          <div>
            <dt>Panggilan bulan ini</dt>
            <dd>{status.calls}</dd>
          </div>
          <div>
            <dt>Antrean</dt>
            <dd>
              {status.pending} menunggu · {status.done} selesai ·{" "}
              {status.failed} gagal
            </dd>
          </div>
          {status.private > 0 && (
            <div>
              <dt>Hanya boleh dinilai lokal</dt>
              <dd>{status.private} paket dari akun vendor</dd>
            </div>
          )}
        </dl>
      </section>
      <section className="panel setting">
        <h2>
          <Briefcase size={18} />
          Profil layanan
        </h2>
        <p>
          Versi {status.profile_version}. Dipakai sebagai pembanding ruang
          lingkup pekerjaan.
        </p>
        <dl>
          {status.services.map((service) => (
            <div key={service.id}>
              <dt>{service.name}</dt>
              <dd>{service.text}</dd>
            </div>
          ))}
        </dl>
      </section>
    </>
  );
}

export default function SettingsPage() {
  const { data, error, refetch } = useQuery({
    queryKey: ["ai"],
    queryFn: getAIStatus,
    refetchInterval: 30_000,
  });
  return (
    <Workspace>
      <div className="heading">
        <div>
          <h1>Pengaturan</h1>
          <p>Status analisis, pemakaian biaya dan profil layanan.</p>
        </div>
      </div>
      {error && (
        <div className="notice warning" role="alert">
          <AlertCircle />
          {error.message}
          <button className="secondary" onClick={() => void refetch()}>
            Coba lagi
          </button>
        </div>
      )}
      {!data && !error && <p role="status">Memuat pengaturan…</p>}
      {data && <Analysis status={data} />}
    </Workspace>
  );
}
