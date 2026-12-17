import * as Dialog from "@radix-ui/react-dialog";
import {
  ArrowRight,
  CheckCircle2,
  ChevronRight,
  CircleAlert,
  Clock3,
  ExternalLink,
  LockKeyhole,
  X,
} from "lucide-react";
import { Link } from "react-router-dom";
import { dateLabel } from "../tenders/format";
import type { Source } from "./api";
import { VendorAccess } from "./VendorAccess";
import "./coverage.css";

const statuses = {
  queued: [
    "Dalam antrean",
    Clock3,
    "Pemeriksaan akan dimulai saat pekerja tersedia.",
  ],
  running: [
    "Memeriksa",
    Clock3,
    "Pemeriksaan sedang berjalan. Hasil sebelumnya masih tersedia.",
  ],
  complete: [
    "Lengkap",
    CheckCircle2,
    "Seluruh halaman dalam cakupan pemeriksaan berhasil dibaca.",
  ],
  partial: [
    "Sebagian",
    CircleAlert,
    "Periksa halaman atau dokumen yang belum terbaca di portal resmi.",
  ],
  failed: [
    "Gagal",
    CircleAlert,
    "Periksa alamat portal. Data sebelumnya tetap tersedia selama menunggu pemeriksaan berikutnya.",
  ],
  access_required: [
    "Perlu akun",
    LockKeyhole,
    "Masuk di portal resmi lalu hubungkan sesinya di bawah.",
  ],
  unscheduled: [
    "Tanpa jadwal",
    Clock3,
    "Tambahkan URL ini melalui formulir sumber untuk memulai pemeriksaan.",
  ],
} as const;

export function Coverage({ source }: { source: Source }) {
  const report = source.coverage;
  if (!report)
    return (
      <span className="badge">
        <Clock3 size={13} />
        Belum diperiksa
      </span>
    );
  const [label, Icon, hint] = statuses[report.status];
  const host = new URL(source.url).hostname;
  const external = (url: string, title: string) => (
    <a href={url} target="_blank" rel="noopener noreferrer">
      {title} <ExternalLink size={14} />
    </a>
  );
  return (
    <Dialog.Root>
      <Dialog.Trigger
        className={"badge coverage-trigger " + report.status}
        aria-label={label + " · " + host}
      >
        <Icon size={14} />
        {label}
        <ChevronRight size={14} />
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="overlay" />
        <Dialog.Content className="dialog coverage">
          <span className={"badge " + report.status}>
            <Icon size={14} />
            {label}
          </span>
          <Dialog.Title>Pemeriksaan sumber</Dialog.Title>
          <Dialog.Description>{host}</Dialog.Description>
          <div className="coverage-report">
            {report.checked_at && (
              <strong>
                {report.pages} halaman · {report.package_count} paket
              </strong>
            )}
            {report.locked_count > 0 && (
              <p>{report.locked_count} detail paket memerlukan akun.</p>
            )}
            {report.reason && <p>{report.reason}</p>}
            <p>{hint}</p>
          </div>
          <dl>
            <div>
              <dt>Terakhir diperiksa</dt>
              <dd>
                {report.checked_at
                  ? dateLabel(report.checked_at)
                  : "Belum diperiksa"}
              </dd>
            </div>
            <div>
              <dt>Terakhir lengkap</dt>
              <dd>
                {report.last_success_at
                  ? dateLabel(report.last_success_at)
                  : "Belum pernah"}
              </dd>
            </div>
            <div>
              <dt>
                {report.status === "queued"
                  ? "Masuk antrean"
                  : "Jadwal berikutnya"}
              </dt>
              <dd>
                {report.next_check_at
                  ? dateLabel(report.next_check_at)
                  : "Belum dijadwalkan"}
              </dd>
            </div>
          </dl>
          <div className="coverage-links">
            {external(source.url, "Buka portal resmi")}
            {report.list_url &&
              report.list_url !== source.url &&
              external(report.list_url, "Daftar tender resmi")}
            {report.resume_url &&
              external(report.resume_url, "Halaman belum selesai")}
          </div>
          {(source.access ||
            report.locked_count > 0 ||
            report.status === "access_required") && (
            <VendorAccess source={source} />
          )}
          <Link
            className="primary"
            to={"/tenders?source_id=" + encodeURIComponent(source.id)}
          >
            Lihat tender sumber ini <ArrowRight size={15} />
          </Link>
          <Dialog.Close className="icon close" aria-label="Tutup pemeriksaan">
            <X />
          </Dialog.Close>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
