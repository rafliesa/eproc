import { lazy, Suspense, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useLocation, useNavigate, useSearchParams } from "react-router-dom";
import {
  AlertCircle,
  CheckCircle2,
  FileSpreadsheet,
  RefreshCw,
  Search,
  X,
} from "lucide-react";
import { Workspace } from "@/components/Workspace";
import { PortalIllustration } from "@/components/PortalIllustration";
import { importSources, listSources, type Source } from "./api";
import { AddSource } from "./AddSource";

const SourceTable = lazy(() => import("./SourceTable"));

export function SourcesPage() {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [term, setTerm] = useState(params.get("q") ?? "");
  const [saved, setSaved] = useState<{ source: Source; created: boolean }>();
  const query = useQuery({
    queryKey: ["sources"],
    queryFn: listSources,
    refetchInterval: 30_000,
  });
  const sources = query.data ?? [];
  const excelCount = sources.filter((s) => s.source_number !== null).length;
  const empty = query.isSuccess && !sources.length;
  const showAll = () => {
    setTerm("");
    navigate("/");
  };

  const importer = useMutation({
    mutationFn: importSources,
    onMutate: () => setSaved(undefined),
    onSuccess: async () => {
      showAll();
      await query.refetch();
    },
  });
  const onSave = async (source: Source, created: boolean) => {
    importer.reset();
    showAll();
    setSaved({ source, created });
    await query.refetch();
  };
  const report = importer.data;
  const actions = (
    <div className="actions">
      <button
        className="secondary"
        disabled={importer.isPending}
        onClick={() => importer.mutate()}
      >
        <FileSpreadsheet className="excel" size={17} />
        {importer.isPending ? "Mengimpor…" : "Impor Excel"}
      </button>
      <AddSource disabled={importer.isPending} onSave={onSave} />
    </div>
  );

  const search = term.trim().toLowerCase();
  const filtered = sources.filter(({ url, source_number: n }) => {
    if (
      (pathname === "/excel" && n === null) ||
      (pathname === "/manual" && n !== null)
    )
      return false;
    return url.toLowerCase().includes(search) || String(n ?? "") === search;
  });
  const selected = filtered.findIndex((s) => s.id === saved?.source.id);
  if (selected > 0) filtered.unshift(...filtered.splice(selected, 1));

  return (
    <Workspace
      counts={
        query.data && [sources.length, excelCount, sources.length - excelCount]
      }
    >
      <div className="heading">
        <div>
          <h1>Sumber pengadaan</h1>
          <p>Kelola daftar portal pengadaan untuk pencarian tender.</p>
        </div>
        {!!sources.length && actions}
      </div>
      {query.error && (
        <div className="notice warning" role="alert">
          <AlertCircle />
          <span>
            {query.error.message}{" "}
            {sources.length > 0 && "Daftar terakhir tetap ditampilkan."}
          </span>
          <button
            className="secondary"
            disabled={query.isFetching}
            onClick={() => void query.refetch()}
          >
            Coba lagi
          </button>
        </div>
      )}
      {importer.error && (
        <div className="notice warning" role="alert">
          <AlertCircle />
          {importer.error.message}
        </div>
      )}
      {(report || saved) && (
        <div className="notice" role="status">
          <CheckCircle2 />
          <div className="grow">
            {report && (
              <>
                <strong>Impor selesai</strong> · {report.created} sumber baru,{" "}
                {report.existing} sudah terdaftar.
                {report.errors.map(({ cell, source_number }) => (
                  <p key={cell}>
                    Sel <b>{cell}</b>
                    {source_number !== null &&
                      " (No. " + source_number + ")"}{" "}
                    dilewati karena URL tidak valid.
                  </p>
                ))}
              </>
            )}
            {saved &&
              (saved.created
                ? "Sumber berhasil ditambahkan."
                : "Sumber sudah terdaftar. Tidak ada duplikat yang dibuat.")}
          </div>
          <button
            className="icon"
            aria-label="Tutup pemberitahuan"
            onClick={() => {
              importer.reset();
              setSaved(undefined);
            }}
          >
            <X />
          </button>
        </div>
      )}
      {query.isPending && (
        <p role="status" className="no-results">
          Memuat sumber…
        </p>
      )}
      {empty && (
        <section className="empty panel">
          <PortalIllustration />
          <h2>Belum ada sumber</h2>
          <p>
            Impor daftar portal dari <strong>Data.xlsx</strong> atau tambahkan
            URL pengadaan satu per satu.
          </p>
          {actions}
        </section>
      )}
      {sources.length > 0 && (
        <section className="panel">
          <div className="toolbar">
            <h2>
              {pathname === "/excel"
                ? "Dari Excel"
                : pathname === "/manual"
                  ? "Manual"
                  : "Semua sumber"}{" "}
              <span>{filtered.length}</span>
            </h2>
            <div className="search">
              <Search size={17} />
              <input
                aria-label="Cari sumber"
                placeholder="Cari sumber…"
                type="search"
                value={term}
                onChange={(e) => setTerm(e.target.value)}
              />
            </div>
            <button
              className="icon secondary"
              aria-label="Muat ulang daftar"
              title="Muat ulang daftar"
              disabled={query.isFetching}
              onClick={() => void query.refetch()}
            >
              <RefreshCw className={query.isFetching ? "animate-spin" : ""} />
            </button>
          </div>
          <Suspense
            fallback={
              <p className="no-results" role="status">
                Memuat tabel…
              </p>
            }
          >
            <SourceTable
              key={JSON.stringify([
                term,
                pathname,
                saved?.source.id,
                report?.created,
              ])}
              sources={filtered}
              highlight={saved?.source.id}
              clear={showAll}
            />
          </Suspense>
        </section>
      )}
    </Workspace>
  );
}
