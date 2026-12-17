import { useQuery } from "@tanstack/react-query";
import {
  ArrowLeft,
  ArrowUpRight,
  AlertCircle,
  CalendarClock,
  History,
  FileText,
  Landmark,
  MapPin,
} from "lucide-react";
import { Link, useLocation, useParams } from "react-router-dom";
import { Workspace } from "@/components/Workspace";
import { getTender, type TenderDetail } from "./api";
import { dateLabel, money, RegistrationBadge } from "./format";
import { Relevance } from "./Relevance";
import "./list.css";
import "./detail.css";

const fields = {
  registration_start: "Mulai pendaftaran",
  registration_end: "Batas pendaftaran",
  offer_end: "Batas penawaran",
  published_at: "Tanggal pengumuman",
  hps: "HPS",
  budget: "Pagu",
  category: "Kategori",
  method: "Metode pengadaan",
  source_status: "Tahap di daftar",
  detail_stage: "Tahap di detail",
  title: "Nama paket",
  organizer: "Instansi",
  location: "Lokasi",
  description: "Uraian",
  requirements: "Persyaratan",
  code: "Kode paket",
  official_url: "Tautan resmi",
  detail_status: "Akses detail",
  currency: "Mata uang",
};
const unknown = "Belum diketahui";
function VersionHistory({ tender }: { tender: TenderDetail }) {
  return (
    <section className="panel info">
      <h2>
        <History />
        Riwayat perubahan
      </h2>
      <p className="sub">
        {tender.versions.length} versi · {tender.check_count} pemeriksaan
      </p>
      {tender.versions.map((version, i) => {
        const older = tender.versions[i + 1];
        const changed = (
          Object.keys(fields) as Array<keyof typeof fields>
        ).filter((key) => older && version[key] !== older[key]);
        function value(v: typeof version, k: keyof typeof fields) {
          const raw = v[k];
          if (raw == null) return unknown;
          if (typeof raw === "number") return money(raw);
          if (
            [
              "registration_start",
              "registration_end",
              "offer_end",
              "published_at",
            ].includes(k)
          )
            return dateLabel(raw);
          if (k === "detail_status")
            return {
              available: "Tersedia",
              unavailable: "Tidak tersedia",
              access_required: "Perlu akun",
            }[v.detail_status!];
          return raw;
        }
        return (
          <div key={version.id} className="revision">
            <strong>Versi {tender.versions.length - i}</strong>{" "}
            <span>· {dateLabel(version.observed_at)}</span>
            {older &&
              JSON.stringify(older.links) !== JSON.stringify(version.links) && (
                <p>Jadwal atau dokumen pendukung berubah.</p>
              )}
            {!older ? (
              <p>Pertama kali tercatat</p>
            ) : (
              changed.map((k) => (
                <p key={k}>
                  {fields[k]} · {value(older, k)} → {value(version, k)}
                </p>
              ))
            )}
          </div>
        );
      })}
    </section>
  );
}

function Info({ tender: t }: { tender: TenderDetail }) {
  return (
    <>
      <section className="panel tender-intro">
        <div className="tender-key">
          <RegistrationBadge status={t.registration_status} />
          {t.is_sample && <span className="sample-label">Contoh</span>}
          <span>{t.code || "Kode belum diketahui"}</span>
        </div>
        <h1>{t.title}</h1>
        <div className="org">
          <span>
            <Landmark />
            {t.organizer ?? unknown}
          </span>
          <span>
            <MapPin />
            {t.location ?? unknown}
          </span>
        </div>
        <div className="deadline">
          <div>
            <span>Batas pendaftaran</span>
            <strong>{dateLabel(t.registration_end)}</strong>
            <p>{t.status_reason}</p>
          </div>
          <a
            className="primary"
            href={t.is_sample ? t.source_url : t.official_url}
            target="_blank"
            rel="noopener noreferrer"
          >
            Buka portal resmi <ArrowUpRight size={18} />
          </a>
        </div>
        {t.is_sample && (
          <p className="sub">
            Data simulasi lokal. Tautan mengarah ke beranda pengadaan.
          </p>
        )}
      </section>
      {(t.check_status !== "complete" ||
        t.detail_status === "access_required") && (
        <div role="status" className="notice warning">
          <AlertCircle />
          <div>
            <strong>
              {t.detail_status === "access_required" ||
              t.check_status === "access_required"
                ? "Detail memerlukan akun"
                : t.check_status === "failed"
                  ? "Pemeriksaan terakhir gagal"
                  : "Data terbaca sebagian"}
            </strong>
            <p>
              {t.check_reason} Data terakhir yang tersedia tetap ditampilkan.
            </p>
            {(t.detail_status === "access_required" ||
              t.check_status === "access_required") && (
              <Link
                className="notice-link"
                to={"/?" + new URLSearchParams({ q: t.source_url })}
              >
                Atur akun di halaman Sumber
              </Link>
            )}
          </div>
        </div>
      )}
      <div className="tender-columns">
        <div>
          <section className="info panel">
            <h2>
              <FileText />
              Informasi paket
            </h2>
            <dl className="values">
              <div>
                <dt>Harga perkiraan sendiri (HPS)</dt>
                <dd>{money(t.hps)}</dd>
              </div>
              <div>
                <dt>Pagu</dt>
                <dd>{money(t.budget)}</dd>
              </div>
              <div>
                <dt>Kategori</dt>
                <dd>{t.category ?? unknown}</dd>
              </div>
              <div>
                <dt>Metode pengadaan</dt>
                <dd>{t.method ?? unknown}</dd>
              </div>
            </dl>
            <h3>Uraian</h3>
            <p>{t.description ?? unknown}</p>
            <h3>Persyaratan</h3>
            <p>{t.requirements ?? unknown}</p>
          </section>
          <Relevance tender={t} />
          {t.links.length > 0 && (
            <section className="panel info documents">
              <h2>
                <FileText />
                Jadwal dan dokumen
              </h2>
              {t.links.map((link) => (
                <div key={link.kind + link.url}>
                  <h3>
                    {
                      {
                        kak: "Kerangka acuan kerja",
                        schedule: "Jadwal resmi",
                        attachment: "Lampiran",
                      }[link.kind]
                    }
                  </h3>
                  <a href={link.url} target="_blank" rel="noopener noreferrer">
                    {link.title} <ArrowUpRight size={15} />
                  </a>
                  {link.text ? (
                    <details>
                      <summary>Teks yang terbaca</summary>
                      <p>{link.text}</p>
                    </details>
                  ) : (
                    <p>Teks belum tersedia. Periksa dokumen resmi.</p>
                  )}
                </div>
              ))}
            </section>
          )}
          <VersionHistory tender={t} />
        </div>
        <div>
          <section className="info panel">
            <h2>
              <CalendarClock />
              Jadwal
            </h2>
            <dl className="schedule">
              {(
                [
                  "published_at",
                  "registration_start",
                  "registration_end",
                  "offer_end",
                ] as const
              ).map((key) => (
                <div key={key}>
                  <dt>{fields[key]}</dt>
                  <dd>{dateLabel(t[key])}</dd>
                </div>
              ))}
            </dl>
          </section>
          <section className="info panel">
            <h2>Verifikasi sumber</h2>
            <dl className="schedule">
              <div>
                <dt>Portal</dt>
                <dd>{new URL(t.source_url).hostname}</dd>
              </div>
              <div>
                <dt>Tahap di daftar</dt>
                <dd>{t.source_status}</dd>
              </div>
              <div>
                <dt>Tahap di detail</dt>
                <dd>{t.detail_stage ?? unknown}</dd>
              </div>
              <div>
                <dt>Data terakhir terbaca</dt>
                <dd>{dateLabel(t.observed_at)}</dd>
              </div>
              <div>
                <dt>Pemeriksaan terakhir</dt>
                <dd>{dateLabel(t.checked_at)}</dd>
              </div>
            </dl>
            {Object.keys(t.evidence).length > 0 && (
              <details>
                <summary>Bukti pengambilan</summary>
                {Object.entries(t.evidence).map(([key, raw]) => (
                  <p key={key}>
                    <b>
                      {Object.hasOwn(fields, key)
                        ? fields[key as keyof typeof fields]
                        : key}
                    </b>{" "}
                    · {raw}
                  </p>
                ))}
              </details>
            )}
          </section>
        </div>
      </div>
    </>
  );
}

export default function TenderPage() {
  const { id = "" } = useParams();
  const { search } = useLocation();
  const { data, error, isPending, refetch } = useQuery({
    queryKey: ["tender", id],
    queryFn: () => getTender(id),
  });
  return (
    <Workspace>
      <div className="tender-page">
        <Link className="back-link" to={"/tenders" + search}>
          <ArrowLeft size={16} />
          Kembali ke semua tender
        </Link>
        {isPending && <p role="status">Memuat detail…</p>}
        {error && (
          <div role="alert" className="notice warning">
            {error.message}
            <button className="secondary" onClick={() => void refetch()}>
              Coba lagi
            </button>
          </div>
        )}
        {data && <Info tender={data} />}
      </div>
    </Workspace>
  );
}
