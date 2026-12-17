"""Replay synthetic public tender pages locally, without contacting a portal."""

from datetime import UTC, datetime, timedelta, timezone
from urllib.parse import urlsplit

from sqlalchemy import Engine, delete, select
from sqlalchemy.orm import Session

from app.ai.contract import MAX_OUTPUT, AnalysisRequest, validate_result
from app.ai.providers import SimulatedProvider
from app.db import get_engine
from app.models import Analysis, Tender, TenderAnalysis, TenderCheck, TenderVersion
from app.modules.analysis import link_tenders
from app.modules.sources import save_source, validate_url
from app.modules.tender_types import CheckResult
from app.modules.tenders import record_check
from app.scraping.table import parse_table

WIB = timezone(timedelta(hours=7))
PORTALS = {
    "UB": ("https://silapetro.ub.ac.id/", "Universitas Brawijaya", "Malang"),
    "UPI": (
        "https://sipbaja.upi.edu/umum",
        "Universitas Pendidikan Indonesia",
        "Bandung",
    ),
}
# Synthetic packages only. Never claim an invented path is a real detail page.
PACKAGES = [
    ("Pembuatan papan nama gedung kuliah", "Barang", 285_000_000),
    ("Pengadaan reagen laboratorium", "Barang", None),
    ("Perbaikan jalan akses kampus", "Konstruksi", 1_250_000_000),
    ("Pemasangan penunjuk arah kawasan kampus", "Konstruksi", 420_000_000),
    ("Percetakan buku pedoman mahasiswa", "Barang", 175_000_000),
    ("Pemeliharaan taman fakultas", "Jasa lainnya", 320_000_000),
    ("Pengadaan meja dan kursi ruang kelas", "Barang", 890_000_000),
    ("Renovasi gedung perpustakaan", "Konstruksi", 3_450_000_000),
    ("Jasa kebersihan gedung perkuliahan", "Jasa lainnya", 960_000_000),
    ("Penyediaan perangkat jaringan", "Barang", 725_000_000),
    ("Pengawasan pembangunan laboratorium", "Konsultansi", 550_000_000),
    ("Pemeliharaan marka parkir", "Konstruksi", 210_000_000),
    ("Pengadaan sistem tata suara aula", "Barang", 680_000_000),
    ("Pemasangan neon box dan signage fakultas", "Konstruksi", 395_000_000),
    ("Perencanaan ruang terbuka hijau", "Konsultansi", 165_000_000),
    ("Penataan area olahraga", "Konstruksi", 675_000_000),
]


def sample_pages(portal: str, now: datetime, extended: bool) -> CheckResult:
    base, organizer, city = PORTALS[portal]
    rows = []
    documents = {}

    def date(days: int) -> str:
        return (now.astimezone(WIB) + timedelta(days=days)).strftime(
            "%d/%m/%Y 15:00 WIB"
        )

    for i, (title, category, hps) in enumerate(PACKAGES, start=1):
        if portal == "UPI" and i > 2:
            break
        code = f"DEMO-{portal}-{i:02}"
        path = f"/contoh/{code}"
        rows.append(
            f'<tr><td>{code}</td><td><a href="{path}">{title}</a></td>'
            f"<td>{organizer}</td><td>Dalam proses</td></tr>"
        )
        stage = {2: "Selesai", 3: "Evaluasi penawaran", 4: "Dibatalkan"}.get(
            i, "Pendaftaran"
        )
        days = -2 if i == 3 else i + (2 if i == 1 and extended else 0)
        info = {
            "Kode Tender": code,
            "Tahap Tender": stage,
            "Nilai HPS": f"Rp {hps}" if hps else "-",
            "Pagu": f"Rp {hps + 25_000_000}" if hps else "-",
            "Kategori": category,
            "Lokasi": city,
            "Metode": "Tender",
            "Persyaratan": "Profil penyedia dan bukti pengalaman pekerjaan sejenis.",
            "Uraian": f"{title} di lingkungan {organizer}, termasuk persiapan dan serah terima.",
            "Tanggal Pengumuman": date(-7),
            "Awal Pendaftaran": date(2 if i == 5 else -5),
            "Akhir Pendaftaran": date(days) if i != 6 else "-",
            "Batas Penawaran": date(days + 4),
        }
        documents[path] = (
            "<table>"
            + "".join(
                f"<tr><th>{label}</th><td>{value}</td></tr>"
                for label, value in info.items()
            )
            + "</table>"
        )

    html = (
        "<table><thead><tr><th>Kode Tender</th><th>Nama Paket</th>"
        "<th>Instansi</th><th>Tahap Tender</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table>"
    )

    result = parse_table(html, base, lambda url: documents[urlsplit(url).path])
    if result.status != "complete" or len(result.items) != len(rows):
        raise RuntimeError("Sampel tidak terbaca lengkap.")
    for item in result.items:
        item.official_url = base
        item.evidence["official_url"] = "Simulasi · beranda portal"
    return result


def replay(session: Session, now: datetime) -> None:
    # Only replace explicitly marked demo records. Live observations are independent.
    session.execute(delete(Tender).where(Tender.is_sample))
    session.execute(delete(TenderCheck).where(TenderCheck.is_sample))
    for portal, (base, _, _) in PORTALS.items():
        source, _ = save_source(session, validate_url(base), queue_check=False)
        initial = sample_pages(portal, now, False)
        for hours in [12, 6, 0]:
            result = initial
            if hours == 0:
                result = (
                    sample_pages(portal, now, True)
                    if portal == "UB"
                    else CheckResult(
                        status="failed",
                        items=[],
                        reason="Simulasi portal tidak merespons.",
                    )
                )
            record_check(
                session, source.id, result, now - timedelta(hours=hours), is_sample=True
            )


def assess(engine: Engine, now: datetime) -> None:
    """Assess samples with the local simulation, leaving the first two unrated."""
    with Session(engine) as session, session.begin():
        link_tenders(session, now, samples=True)
        unrated = []
        for analysis, tender, payload in session.execute(
            select(Analysis, TenderAnalysis, TenderVersion.payload)
            .join(TenderAnalysis, TenderAnalysis.key == Analysis.key)
            .join(TenderVersion, TenderVersion.id == TenderAnalysis.version_id)
            .join(Tender, Tender.id == TenderAnalysis.tender_id)
            .where(Tender.is_sample)
        ).all():
            if payload["title"] in {PACKAGES[0][0], PACKAGES[1][0]}:
                session.delete(tender)
                unrated.append(analysis.key)
            elif analysis.status != "done":
                request = AnalysisRequest.model_validate(analysis.input)
                answer = SimulatedProvider().complete(
                    "", request.model_dump_json(), MAX_OUTPUT
                )
                analysis.result = validate_result(request, answer.text).model_dump()
                analysis.status = "done"
                analysis.provider = SimulatedProvider.name
                analysis.model = SimulatedProvider.model
                analysis.completed_at = now
        session.flush()
        # Nothing else may spend money on leftover sample input.
        session.execute(
            delete(Analysis).where(
                Analysis.key.in_(unrated),
                Analysis.status == "pending",
                Analysis.key.not_in(select(TenderAnalysis.key)),
            )
        )


if __name__ == "__main__":
    started = datetime.now(UTC)
    with Session(get_engine()) as session, session.begin():
        replay(session, started)
    assess(get_engine(), started)
    with Session(get_engine()) as session:
        count = len(session.scalars(select(Tender.id).where(Tender.is_sample)).all())
    print(f"{count} paket contoh tersimpan. Buka /tenders untuk melihatnya.")
