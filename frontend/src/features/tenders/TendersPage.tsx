import { useState, type FormEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  BriefcaseBusiness,
  ChevronLeft,
  ChevronRight,
  CircleAlert,
  Inbox,
  LoaderCircle,
  RefreshCw,
  SlidersHorizontal,
  X,
} from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import { Workspace } from "../../components/Workspace";
import { listTenders, states, type Tender, type TenderList } from "./api";
import { dateLabel, money, RegistrationBadge } from "./format";
import "./list.css";

const filterFields = [
  "status",
  "source_id",
  "organizer",
  "location",
  "min_hps",
  "max_hps",
] as const;
const sortOptions = {
  deadline: "Tenggat terdekat",
  newest: "Terbaru",
  hps_desc: "HPS tertinggi",
  title: "Judul A–Z",
};
const checkLabels = {
  partial: "Pemeriksaan parsial",
  failed: "Pemeriksaan gagal",
  access_required: "Akses diperlukan",
};
const integer = new Intl.NumberFormat("id-ID");

function queryLink(params: URLSearchParams, page: number) {
  const updated = new URLSearchParams(params);
  if (page === 1) updated.delete("page");
  else updated.set("page", String(page));
  return { pathname: "/tenders", search: updated.toString() };
}

function TenderFilters({
  params,
  sources,
  apply,
  clear,
  active,
}: {
  params: URLSearchParams;
  sources: TenderList["sources"];
  apply: (filters: FormData) => void;
  clear: () => void;
  active: boolean;
}) {
  const [error, setError] = useState("");
  const sourceId = params.get("source_id") ?? "";
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const filters = new FormData(event.currentTarget);
    const min = String(filters.get("min_hps"));
    const max = String(filters.get("max_hps"));
    if (min && max && BigInt(min) > BigInt(max)) {
      setError(
        "HPS maksimum harus sama dengan atau lebih besar dari HPS minimum.",
      );
      event.currentTarget
        .querySelector<HTMLInputElement>("[name=max_hps]")
        ?.focus();
      return;
    }
    setError("");
    apply(filters);
  }
  return (
    <form
      className="tender-filters"
      aria-label="Filter tender"
      onSubmit={submit}
    >
      <div className="tender-filters-heading">
        <SlidersHorizontal size={16} aria-hidden="true" />
        <h2>Filter tender</h2>
      </div>
      <div className="tender-filter-grid">
        <label>
          Status pendaftaran
          <select name="status" defaultValue={params.get("status") ?? ""}>
            <option value="">Semua status</option>
            {Object.entries(states).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Sumber
          <select name="source_id" defaultValue={sourceId}>
            <option value="">Semua sumber</option>
            {sourceId && !sources.some(({ id }) => id === sourceId) && (
              <option value={sourceId}>Sumber terpilih</option>
            )}
            {sources.map(({ id, url }) => {
              const portal = new URL(url);
              const duplicateHost = sources.some(
                (source) =>
                  source.id !== id && new URL(source.url).host === portal.host,
              );
              return (
                <option key={id} value={id}>
                  {duplicateHost ? url : portal.host}
                </option>
              );
            })}
          </select>
        </label>
        <label>
          Penyelenggara
          <input
            name="organizer"
            placeholder="Nama instansi"
            defaultValue={params.get("organizer") ?? ""}
            maxLength={300}
          />
        </label>
        <label>
          Lokasi
          <input
            name="location"
            placeholder="Kota atau provinsi"
            defaultValue={params.get("location") ?? ""}
            maxLength={300}
          />
        </label>
        <label>
          HPS minimum
          <input
            name="min_hps"
            inputMode="numeric"
            pattern="[0-9]+"
            placeholder="Rp"
            title="Masukkan angka tanpa titik atau koma"
            defaultValue={params.get("min_hps") ?? ""}
          />
        </label>
        <label>
          HPS maksimum
          <input
            name="max_hps"
            inputMode="numeric"
            pattern="[0-9]+"
            placeholder="Rp"
            title="Masukkan angka tanpa titik atau koma"
            defaultValue={params.get("max_hps") ?? ""}
            aria-invalid={Boolean(error)}
            aria-describedby={error ? "tender-filter-error" : undefined}
          />
        </label>
      </div>
      {error && (
        <p id="tender-filter-error" role="alert">
          {error}
        </p>
      )}
      <div className="tender-filter-actions">
        {active && (
          <button type="button" className="tender-clear" onClick={clear}>
            Hapus filter
          </button>
        )}
        <button className="primary" type="submit">
          Terapkan filter
        </button>
      </div>
    </form>
  );
}

function TenderTable({ items, search }: { items: Tender[]; search: string }) {
  return (
    <table className="tender-table" role="table" aria-label="Daftar tender">
      <thead role="rowgroup">
        <tr role="row">
          <th scope="col" role="columnheader">
            Paket tender
          </th>
          <th scope="col" role="columnheader">
            Pendaftaran
          </th>
          <th scope="col" role="columnheader">
            Batas pendaftaran
          </th>
          <th scope="col" role="columnheader">
            HPS
          </th>
          <th scope="col" role="columnheader">
            Relevansi
          </th>
        </tr>
      </thead>
      <tbody role="rowgroup">
        {items.map((item) => (
          <tr key={item.id} role="row">
            <td role="cell" className="tender-package">
              <div className="tender-title-row">
                <span className="tender-package-icon">
                  <BriefcaseBusiness size={17} aria-hidden="true" />
                </span>
                <div className="tender-title-content">
                  <Link
                    className="tender-title"
                    to={{
                      pathname: `/tenders/${encodeURIComponent(item.id)}`,
                      search,
                    }}
                  >
                    {item.title}
                  </Link>
                  <div className="tender-origin">
                    {item.organizer && <span>{item.organizer}</span>}
                    <span>{new URL(item.source_url).host}</span>
                  </div>
                  <div className="tender-identifiers">
                    {item.code && (
                      <span className="tender-code">{item.code}</span>
                    )}
                    {item.is_sample && (
                      <span className="tender-sample">Contoh</span>
                    )}
                  </div>
                </div>
              </div>
            </td>
            <td role="cell">
              <span className="tender-cell-label" aria-hidden="true">
                Pendaftaran
              </span>
              <RegistrationBadge status={item.registration_status} />
              {item.check_status !== "complete" && (
                <span className="tender-check-label">
                  <CircleAlert size={13} aria-hidden="true" />
                  {checkLabels[item.check_status]}
                </span>
              )}
            </td>
            <td role="cell">
              <span className="tender-cell-label" aria-hidden="true">
                Batas pendaftaran
              </span>
              <span className="tender-number">
                {dateLabel(item.registration_end)}
              </span>
            </td>
            <td role="cell">
              <span className="tender-cell-label" aria-hidden="true">
                HPS
              </span>
              <span className="tender-number">
                {money(item.hps, item.currency ?? "IDR")}
              </span>
            </td>
            <td role="cell">
              <span className="tender-cell-label" aria-hidden="true">
                Relevansi
              </span>
              <span className="tender-unrated">Belum dinilai</span>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export default function TendersPage() {
  const [params, setParams] = useSearchParams();
  const request = new URLSearchParams(params);
  request.set("page_size", "10");
  request.sort();
  const result = useQuery({
    queryKey: ["tenders", request.toString()],
    queryFn: () => listTenders(request),
  });
  const list = result.data;
  const search = params.get("q");
  const activeFilters = Boolean(
    search || filterFields.some((field) => params.get(field)),
  );
  const sort = params.get("sort") ?? "deadline";
  const sourceId = params.get("source_id");
  const visibleSources =
    list?.sources.filter(({ id }) => !sourceId || id === sourceId) ?? [];
  const warnings = visibleSources.filter(
    ({ check_status }) =>
      check_status === "partial" ||
      check_status === "failed" ||
      check_status === "access_required",
  );
  const warningCounts = Object.entries(checkLabels).flatMap(
    ([status, label]) => {
      const count = warnings.filter(
        ({ check_status }) => check_status === status,
      ).length;
      return count ? [`${label} (${integer.format(count)})`] : [];
    },
  );
  const hasWarnings =
    warnings.length > 0 ||
    list?.items.some(({ check_status }) => check_status !== "complete");
  const lastComplete = visibleSources.reduce<
    TenderList["sources"][number] | undefined
  >((latest, source) => {
    if (source.check_status !== "complete" || !source.checked_at) return latest;
    return latest?.checked_at &&
      Date.parse(latest.checked_at) >= Date.parse(source.checked_at)
      ? latest
      : source;
  }, undefined);
  const checkedAt = list?.items.reduce<string | undefined>(
    (latest, item) =>
      latest && Date.parse(latest) >= Date.parse(item.checked_at)
        ? latest
        : item.checked_at,
    undefined,
  );
  const totalPages = list
    ? Math.max(1, Math.ceil(list.total / list.page_size))
    : 1;

  function update(values: Record<string, string | null>) {
    const next = new URLSearchParams(params);
    next.delete("page");
    for (const [name, value] of Object.entries(values)) {
      if (value) next.set(name, value);
      else next.delete(name);
    }
    setParams(next);
  }
  function clear() {
    update(
      Object.fromEntries(["q", ...filterFields].map((field) => [field, null])),
    );
  }

  return (
    <Workspace>
      <div className="tenders-page">
        <div className="tender-page-heading">
          <div>
            <h1>Semua tender</h1>
            <p>Telusuri paket pengadaan dari portal yang terdaftar.</p>
          </div>
          <button
            className="secondary"
            type="button"
            disabled={result.isFetching}
            onClick={() => void result.refetch()}
          >
            <RefreshCw size={15} aria-hidden="true" />
            Muat ulang daftar
          </button>
        </div>

        <TenderFilters
          key={JSON.stringify(
            [...filterFields, "q"].map((field) => params.get(field)),
          )}
          params={params}
          sources={list?.sources ?? []}
          active={activeFilters}
          apply={(form) =>
            update(
              Object.fromEntries(
                filterFields.map((field) => [
                  field,
                  String(form.get(field)).trim(),
                ]),
              ),
            )
          }
          clear={clear}
        />

        {hasWarnings && (
          <div className="tender-list-warning" role="status">
            <CircleAlert size={18} aria-hidden="true" />
            <div>
              <strong>Sebagian data perlu diperiksa</strong>
              <p>
                {warningCounts.length > 0
                  ? warningCounts.join(" · ") + ". "
                  : ""}
                Cocokkan jadwal dengan portal resmi.
              </p>
            </div>
            <Link to="/">
              Lihat sumber pengadaan <ArrowRight size={14} aria-hidden="true" />
            </Link>
          </div>
        )}

        {result.isError && (
          <div className="tender-list-warning" role="alert">
            <CircleAlert size={18} aria-hidden="true" />
            <div>
              <strong>
                {list
                  ? "Daftar terakhir tetap ditampilkan"
                  : "Daftar tender gagal dimuat"}
              </strong>
              <p>{result.error.message}</p>
            </div>
            <button
              className="secondary"
              type="button"
              disabled={result.isFetching}
              onClick={() => void result.refetch()}
            >
              Coba lagi
            </button>
          </div>
        )}

        <section
          className="tender-results"
          aria-labelledby="tender-results-title"
        >
          <div className="tender-results-header">
            <div>
              <div className="tender-results-summary">
                <h2 id="tender-results-title">Daftar tender</h2>
                {list && (
                  <span className="tender-count">
                    {integer.format(list.total)} tender
                  </span>
                )}
              </div>
              {checkedAt && (
                <p className="tender-checked">
                  Pemeriksaan terbaru di halaman ini{" "}
                  <time dateTime={checkedAt}>{dateLabel(checkedAt)}</time>
                </p>
              )}
            </div>
            <label className="tender-sort">
              Urutkan
              <select
                value={sort}
                onChange={(event) =>
                  update({
                    sort:
                      event.target.value === "deadline"
                        ? null
                        : event.target.value,
                  })
                }
              >
                {!Object.hasOwn(sortOptions, sort) && (
                  <option value={sort} disabled>
                    Pilih urutan
                  </option>
                )}
                {Object.entries(sortOptions).map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
          </div>
          {search && (
            <div className="tender-search-summary">
              <div className="tender-query-chip">
                <span>“{search}”</span>
                <button
                  type="button"
                  onClick={() => update({ q: null })}
                  aria-label="Hapus kata kunci"
                >
                  <X size={14} aria-hidden="true" />
                </button>
              </div>
            </div>
          )}

          {result.isPending && (
            <div className="tender-empty" role="status">
              <LoaderCircle
                className="tender-spinner"
                size={24}
                aria-hidden="true"
              />
              <p>Memuat daftar tender…</p>
            </div>
          )}
          {result.isFetching && list && (
            <span className="sr-only" role="status">
              Memuat ulang daftar tender…
            </span>
          )}
          {list &&
            (list.items.length > 0 ? (
              <>
                <TenderTable items={list.items} search={params.toString()} />
                <footer className="tender-results-footer">
                  <span>
                    {integer.format((list.page - 1) * list.page_size + 1)}–
                    {integer.format(
                      (list.page - 1) * list.page_size + list.items.length,
                    )}{" "}
                    dari {integer.format(list.total)} tender
                  </span>
                  <div
                    className="tender-pagination"
                    role="group"
                    aria-label="Halaman daftar tender"
                  >
                    {list.page > 1 ? (
                      <Link
                        aria-label="Halaman sebelumnya"
                        to={queryLink(params, list.page - 1)}
                      >
                        <ChevronLeft size={17} aria-hidden="true" />
                      </Link>
                    ) : (
                      <button
                        type="button"
                        aria-label="Halaman sebelumnya"
                        disabled
                      >
                        <ChevronLeft size={17} aria-hidden="true" />
                      </button>
                    )}
                    <span>
                      {integer.format(list.page)} / {integer.format(totalPages)}
                    </span>
                    {list.page < totalPages ? (
                      <Link
                        aria-label="Halaman berikutnya"
                        to={queryLink(params, list.page + 1)}
                      >
                        <ChevronRight size={17} aria-hidden="true" />
                      </Link>
                    ) : (
                      <button
                        type="button"
                        aria-label="Halaman berikutnya"
                        disabled
                      >
                        <ChevronRight size={17} aria-hidden="true" />
                      </button>
                    )}
                  </div>
                </footer>
              </>
            ) : (
              <div className="tender-empty">
                <Inbox size={26} aria-hidden="true" />
                {list.total > 0 ? (
                  <>
                    <h3>Halaman ini kosong</h3>
                    <Link to={queryLink(params, 1)}>
                      Kembali ke halaman pertama
                    </Link>
                  </>
                ) : activeFilters ? (
                  <>
                    <h3>Tidak ada tender yang cocok</h3>
                    <p>
                      Sesuaikan kata kunci atau filter untuk mencari paket lain.
                    </p>
                    <button type="button" className="secondary" onClick={clear}>
                      Lihat semua tender
                    </button>
                  </>
                ) : (
                  <>
                    <h3>Belum ada tender</h3>
                    {lastComplete && (
                      <p>
                        Pemeriksaan berhasil terakhir pada{" "}
                        {new URL(lastComplete.url).host}{" "}
                        {lastComplete.is_sample && "(contoh)"}{" "}
                        <time dateTime={lastComplete.checked_at ?? undefined}>
                          {dateLabel(lastComplete.checked_at)}
                        </time>
                        .
                      </p>
                    )}
                    <p>
                      Untuk melihat data contoh di lingkungan lokal, jalankan{" "}
                      <code>make demo</code>.
                    </p>
                  </>
                )}
              </div>
            ))}
        </section>
      </div>
    </Workspace>
  );
}
