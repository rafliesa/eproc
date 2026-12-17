import { BriefcaseBusiness, CircleAlert } from "lucide-react";
import { Link } from "react-router-dom";
import type { Tender } from "./api";
import {
  checkLabels,
  dateLabel,
  money,
  RegistrationBadge,
  RelevanceBadge,
} from "./format";
import "./list.css";

export function TenderTable({
  items,
  search,
  label = "Daftar tender",
}: {
  items: Tender[];
  search: string;
  label?: string;
}) {
  return (
    <table className="tender-table" role="table" aria-label={label}>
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
              <span className="tender-number tender-money">
                {money(item.hps, item.currency ?? "IDR")}
              </span>
            </td>
            <td role="cell">
              <span className="tender-cell-label" aria-hidden="true">
                Relevansi
              </span>
              <RelevanceBadge analysis={item.analysis} />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
