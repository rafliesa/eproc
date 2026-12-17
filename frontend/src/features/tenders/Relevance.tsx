import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Sparkles } from "lucide-react";
import { assessAgain, type TenderDetail } from "./api";
import { dateLabel, RelevanceBadge } from "./format";

function waiting(analysis: TenderDetail["analysis"]) {
  if (!analysis) return "Paket ini belum masuk antrean penilaian.";
  if (analysis.status === "failed")
    return "Hasil penilaian tidak valid sehingga tidak dipakai.";
  if (analysis.local_only)
    return "Detail berasal dari akun vendor dan tidak dikirim ke layanan AI luar.";
  return "Menunggu dinilai. Informasi paket tetap dapat dipakai.";
}

export function Relevance({ tender }: { tender: TenderDetail }) {
  const client = useQueryClient();
  const { analysis } = tender;
  const again = useMutation({
    mutationFn: () => assessAgain(tender.id),
    onSuccess: () =>
      client.invalidateQueries({ queryKey: ["tender", tender.id] }),
  });
  return (
    <section className="info panel">
      <h2>
        <Sparkles />
        Relevansi
      </h2>
      <div className="relevance-result">
        <RelevanceBadge analysis={analysis} />
        {analysis?.simulated && <span className="sample-label">Simulasi</span>}
      </div>
      {analysis?.level ? (
        <>
          <p>{analysis.reason}</p>
          <h3>Dasar penilaian</h3>
          <ul>
            {analysis.evidence.map((text) => (
              <li key={text}>{text}</li>
            ))}
          </ul>
          {analysis.unknowns.length > 0 && (
            <>
              <h3>Belum jelas</h3>
              <ul>
                {analysis.unknowns.map((text) => (
                  <li key={text}>{text}</li>
                ))}
              </ul>
            </>
          )}
          <p className="sub">
            Dinilai {dateLabel(analysis.assessed_at)} dari ruang lingkup
            pekerjaan. Kualifikasi perusahaan belum diperiksa.
          </p>
        </>
      ) : (
        <p>{waiting(analysis)}</p>
      )}
      {again.isError && <p role="alert">{again.error.message}</p>}
      {analysis && analysis.status !== "pending" && !tender.is_sample && (
        <button
          className="secondary"
          disabled={again.isPending}
          onClick={() => again.mutate()}
        >
          Nilai ulang
        </button>
      )}
    </section>
  );
}
