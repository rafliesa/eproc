import { useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  Globe2,
  FileSpreadsheet,
  Link2,
  Clock3,
  SearchX,
} from "lucide-react";
import {
  createColumnHelper,
  flexRender,
  getCoreRowModel,
  getPaginationRowModel,
  useReactTable,
} from "@tanstack/react-table";
import type { Source } from "./api";

const column = createColumnHelper<Source>();
const columns = [
  column.accessor("url", {
    header: "Portal pengadaan",
    cell: ({ getValue }) => {
      const url = getValue();
      const hostname = new URL(url).hostname;
      return (
        <div className="portal">
          <span
            className={
              "site-icon tint-" +
              ((hostname.charCodeAt(0) + hostname.length) % 5)
            }
          >
            <Globe2 size={18} />
          </span>
          <a title={url} href={url} target="_blank" rel="noopener noreferrer">
            <strong>
              {hostname} <ExternalLink size={13} />
            </strong>
            <span>{url}</span>
          </a>
        </div>
      );
    },
  }),
  column.accessor("source_number", {
    header: "Asal sumber",
    cell: ({ getValue }) => {
      const n = getValue();
      return (
        <span className="origin">
          {n === null ? (
            <>
              <Link2 size={16} />
              Manual
            </>
          ) : (
            <>
              <FileSpreadsheet className="excel" size={16} />
              Excel <span>· No. {n}</span>
            </>
          )}
        </span>
      );
    },
  }),
  column.display({
    id: "status",
    header: "Status",
    cell: () => (
      <span className="badge">
        <Clock3 size={13} />
        Belum diperiksa
      </span>
    ),
  }),
];

export default function SourceTable({
  sources,
  highlight,
  clear,
}: {
  sources: Source[];
  highlight?: string;
  clear: () => void;
}) {
  const [pagination, setPagination] = useState({ pageIndex: 0, pageSize: 10 });
  // Keep the table instance local. Its getters read mutable pagination state.
  // eslint-disable-next-line react-hooks/incompatible-library
  const table = useReactTable({
    data: sources,
    columns,
    getRowId: (source) => source.id,
    getCoreRowModel: getCoreRowModel(),
    getPaginationRowModel: getPaginationRowModel(),
    state: { pagination },
    onPaginationChange: setPagination,
  });
  const start = pagination.pageSize * pagination.pageIndex;
  return sources.length ? (
    <>
      <table>
        <thead>
          {table.getHeaderGroups().map((group) => (
            <tr key={group.id}>
              {group.headers.map((header) => (
                <th scope="col" key={header.id}>
                  {flexRender(
                    header.column.columnDef.header,
                    header.getContext(),
                  )}
                </th>
              ))}
            </tr>
          ))}
        </thead>
        <tbody>
          {table.getRowModel().rows.map((row) => (
            <tr key={row.id} className={highlight === row.id ? "selected" : ""}>
              {row.getVisibleCells().map((cell) => (
                <td key={cell.id}>
                  {flexRender(cell.column.columnDef.cell, cell.getContext())}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <footer>
        <span>
          {start + 1}–{Math.min(start + pagination.pageSize, sources.length)}{" "}
          dari {sources.length} sumber
        </span>
        <div className="pager">
          <button
            className="icon"
            aria-label="Halaman sebelumnya"
            disabled={!table.getCanPreviousPage()}
            onClick={() => table.previousPage()}
          >
            <ChevronLeft />
          </button>
          <span>
            {pagination.pageIndex + 1} / {table.getPageCount()}
          </span>
          <button
            className="icon"
            aria-label="Halaman berikutnya"
            disabled={!table.getCanNextPage()}
            onClick={() => table.nextPage()}
          >
            <ChevronRight />
          </button>
        </div>
      </footer>
    </>
  ) : (
    <div className="no-results">
      <SearchX size={30} />
      <h2>Tidak ada sumber yang cocok</h2>
      <button className="secondary" onClick={clear}>
        Lihat semua sumber
      </button>
    </div>
  );
}
