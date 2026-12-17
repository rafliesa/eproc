import { useQuery } from "@tanstack/react-query";
import { ArrowRight, CircleAlert } from "lucide-react";
import { Link } from "react-router-dom";
import { Workspace } from "@/components/Workspace";
import { listTenders } from "./api";
import { TenderTable } from "./TenderTable";

function Section({
  status,
  title,
  hint,
  empty,
}: {
  status: "open" | "unknown";
  title: string;
  hint: string;
  empty: string;
}) {
  const search = new URLSearchParams({ status, sort: "relevance" }).toString();
  const { data, error, isFetching, refetch } = useQuery({
    queryKey: ["tenders", "opportunities", status],
    queryFn: () => listTenders(new URLSearchParams(search + "&page_size=10")),
  });
  const id = "opportunities-" + status;
  return (
    <section className="tender-results opportunities" aria-labelledby={id}>
      <div className="tender-results-header">
        <div>
          <div className="tender-results-summary">
            <h2 id={id}>{title}</h2>
            {data && <span className="tender-count">{data.total} tender</span>}
          </div>
          <p className="tender-checked">{hint}</p>
        </div>
        {data && data.total > data.items.length && (
          <Link className="opportunities-all" to={"/tenders?" + search}>
            Lihat semua <ArrowRight size={14} aria-hidden="true" />
          </Link>
        )}
      </div>
      {error && (
        <div className="tender-list-warning" role="alert">
          <CircleAlert size={18} aria-hidden="true" />
          <p>
            {error.message}
            {data && " Daftar terakhir tetap ditampilkan."}
          </p>
          <button
            className="secondary"
            disabled={isFetching}
            onClick={() => void refetch()}
          >
            Coba lagi
          </button>
        </div>
      )}
      {!data && !error && (
        <p className="no-results" role="status">
          Memuat peluang…
        </p>
      )}
      {data &&
        (data.items.length ? (
          <TenderTable items={data.items} search={search} label={title} />
        ) : (
          <p className="no-results">{empty}</p>
        ))}
    </section>
  );
}

export default function OpportunitiesPage() {
  return (
    <Workspace>
      <div className="tenders-page">
        <div className="tender-page-heading">
          <div>
            <h1>Peluang</h1>
            <p>
              Paket diurutkan dari yang paling sesuai dengan layanan perusahaan,
              lalu tenggat terdekat.
            </p>
          </div>
        </div>
        <Section
          status="open"
          title="Pendaftaran terbuka"
          hint="Jadwal resmi menunjukkan paket masih bisa didaftarkan."
          empty="Belum ada paket dengan pendaftaran terbuka."
        />
        <Section
          status="unknown"
          title="Jadwal perlu diperiksa"
          hint="Tenggat belum jelas. Cocokkan dengan portal resmi."
          empty="Tidak ada paket dengan jadwal yang belum jelas."
        />
      </div>
    </Workspace>
  );
}
