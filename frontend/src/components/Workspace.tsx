import { useState, type ReactNode } from "react";
import * as Dialog from "@radix-ui/react-dialog";
import {
  BookOpen,
  ChevronRight,
  CircleHelp,
  FileSpreadsheet,
  Globe2,
  Link2,
  LogOut,
  Menu,
  Moon,
  PanelLeft,
  Settings,
  Target,
  Sun,
  Search,
  BriefcaseBusiness,
  X,
} from "lucide-react";
import { signOut } from "@/features/session/api";
import { NavLink, useLocation, useNavigate } from "react-router-dom";

const sections = [
  { path: "/", name: "Semua sumber", icon: Globe2 },
  { path: "/excel", name: "Dari Excel", icon: FileSpreadsheet },
  { path: "/manual", name: "Manual", icon: Link2 },
];

function TenderSearch() {
  const navigate = useNavigate();
  const { pathname, search } = useLocation();
  const term = pathname.startsWith("/tenders")
    ? (new URLSearchParams(search).get("q") ?? "")
    : "";
  return (
    <form
      className="global-search"
      role="search"
      aria-label="Pencarian tender"
      onSubmit={(event) => {
        event.preventDefault();
        const q = String(
          new FormData(event.currentTarget).get("q") ?? "",
        ).trim();
        navigate(q ? "/tenders?" + new URLSearchParams({ q }) : "/tenders");
      }}
    >
      <input
        key={term}
        type="search"
        name="q"
        defaultValue={term}
        placeholder="Cari tender, kode, instansi…"
        aria-label="Cari tender"
        maxLength={200}
      />
      <button aria-label="Cari di semua tender" title="Cari di semua tender">
        <Search size={16} />
      </button>
    </form>
  );
}

function Guide() {
  return (
    <Dialog.Root>
      <Dialog.Trigger className="guide" aria-label="Panduan">
        <CircleHelp size={17} />
        <span>Panduan</span>
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="overlay" />
        <Dialog.Content className="dialog">
          <BookOpen className="text-accent" size={26} />
          <Dialog.Title>Panduan eProc</Dialog.Title>
          <Dialog.Description>
            Kelola portal pengadaan dan telusuri paket yang sudah tersimpan.
          </Dialog.Description>
          <h3>Semua tender</h3>
          <p>
            Cari judul, kode atau instansi di bagian atas halaman. Periksa
            tenggat dan status asli di halaman detail. Paket berlabel contoh
            adalah simulasi lokal.
          </p>
          <h3>Peluang</h3>
          <p>
            Paket dengan pendaftaran terbuka diurutkan menurut kecocokan dengan
            layanan perusahaan. Penilaian tidak mengubah jadwal resmi dan tidak
            memeriksa kualifikasi.
          </p>
          <h3>Impor Excel</h3>
          <p>
            Impor membaca kolom Link Eproc dari lembar List tender di Data.xlsx.
            Baris bermasalah akan dilaporkan. Impor ulang tidak menggandakan URL
            yang sama.
          </p>
          <h3>Tambah URL</h3>
          <p>
            Masukkan alamat lengkap halaman pengadaan, tanpa kata sandi atau
            token. Jika sudah ada, sumber yang sama akan ditampilkan.
          </p>
          <h3>Pemeriksaan sumber</h3>
          <p>
            Sumber baru masuk antrean. Saat layanan pemeriksaan aktif, portal
            diperiksa setiap enam jam. Pilih status pada baris sumber untuk
            melihat hasil, jadwal, dan langkah selanjutnya.
          </p>
          <Dialog.Close aria-label="Tutup panduan" className="icon close">
            <X />
          </Dialog.Close>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

type Props = { children: ReactNode; counts?: number[] };

export function Workspace({ children, counts }: Props) {
  const { pathname } = useLocation();
  const [dark, setDark] = useState(
    () => localStorage.getItem("theme") === "dark",
  );
  const [compact, setCompact] = useState(
    () => localStorage.getItem("sidebar") === "compact",
  );
  const [open, setOpen] = useState(false);
  const [signOutFailed, setSignOutFailed] = useState(false);
  const theme = dark ? "Gunakan tema terang" : "Gunakan tema gelap";
  const page = (to: string, name: string, Icon: typeof Globe2) => (
    <NavLink
      to={to}
      title={name}
      aria-label={name}
      onClick={() => setOpen(false)}
    >
      <Icon size={18} />
      <span>{name}</span>
    </NavLink>
  );
  const nav = (
    <div className="nav-body">
      <div className="brand">
        <img src="/mark.svg" alt="" width="33" height="33" />
        <span>eProc</span>
      </div>
      <nav aria-label="Navigasi utama">
        <p className="nav-caption">Pengadaan</p>
        {page("/peluang", "Peluang", Target)}
        {page("/tenders", "Semua tender", BriefcaseBusiness)}
        <p className="nav-caption">Sumber pengadaan</p>
        {sections.map(({ path, name, icon: Icon }, i) => (
          <NavLink
            key={path}
            to={path}
            end
            title={name}
            aria-label={name}
            onClick={() => setOpen(false)}
          >
            <Icon size={18} />
            <span>{name}</span>
            {counts && <small>{counts[i]}</small>}
          </NavLink>
        ))}
        <p className="nav-caption">Aplikasi</p>
        {page("/pengaturan", "Pengaturan", Settings)}
      </nav>
      <div className="company" title="PT Kharisma Cipta Kreasi">
        <div className="avatar">KC</div>
        <span>
          Kharisma Cipta Kreasi<small>Ruang kerja internal</small>
        </span>
      </div>
    </div>
  );
  return (
    <div
      className={"workspace" + (compact ? " compact" : "")}
      data-theme={dark ? "dark" : "light"}
    >
      <aside>{nav}</aside>
      <div className="content">
        <header>
          <button
            className="icon desktop-toggle"
            aria-label={compact ? "Perluas navigasi" : "Ciutkan navigasi"}
            onClick={() => {
              localStorage.setItem("sidebar", compact ? "full" : "compact");
              setCompact(!compact);
            }}
          >
            <PanelLeft />
          </button>
          <Dialog.Root open={open} onOpenChange={setOpen}>
            <Dialog.Trigger
              className="icon mobile-toggle"
              aria-label="Buka navigasi"
            >
              <Menu />
            </Dialog.Trigger>
            <Dialog.Portal>
              <Dialog.Overlay className="overlay" />
              <Dialog.Content aria-describedby={undefined} className="drawer">
                <Dialog.Title className="sr-only">Navigasi</Dialog.Title>
                {nav}
                <Dialog.Close
                  className="icon close"
                  aria-label="Tutup navigasi"
                >
                  <X />
                </Dialog.Close>
              </Dialog.Content>
            </Dialog.Portal>
          </Dialog.Root>
          <span className="divider" />
          <span className="crumb">Ruang kerja</span>
          <ChevronRight size={15} className="crumb" />
          <strong className="crumb">
            {pathname === "/peluang"
              ? "Peluang"
              : pathname === "/pengaturan"
                ? "Pengaturan"
                : pathname === "/tenders"
                  ? "Semua tender"
                  : pathname.startsWith("/tenders/")
                    ? "Detail tender"
                    : "Sumber"}
          </strong>
          <div className="grow" />
          <TenderSearch />
          <Guide />
          <button
            className="icon"
            title={theme}
            aria-label={theme}
            onClick={() => {
              localStorage.setItem("theme", dark ? "light" : "dark");
              setDark(!dark);
            }}
          >
            {dark ? <Sun /> : <Moon />}
          </button>
          <button
            className="icon"
            title="Keluar"
            aria-label="Keluar"
            onClick={() => signOut().catch(() => setSignOutFailed(true))}
          >
            <LogOut />
          </button>
        </header>
        <main>
          {signOutFailed && (
            <div className="notice warning" role="alert">
              Belum berhasil keluar. Coba lagi.
            </div>
          )}
          {children}
        </main>
      </div>
    </div>
  );
}
