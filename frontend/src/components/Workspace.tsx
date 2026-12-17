import { useState, type ReactNode } from "react";
import * as Dialog from "@radix-ui/react-dialog";
import {
  BookOpen,
  ChevronRight,
  CircleHelp,
  FileSpreadsheet,
  Globe2,
  Link2,
  Menu,
  Moon,
  PanelLeft,
  Sun,
  X,
} from "lucide-react";
import { NavLink } from "react-router-dom";

const sections = [
  { path: "/", name: "Semua sumber", icon: Globe2 },
  { path: "/excel", name: "Dari Excel", icon: FileSpreadsheet },
  { path: "/manual", name: "Manual", icon: Link2 },
];

function Guide() {
  return (
    <Dialog.Root>
      <Dialog.Trigger className="guide">
        <CircleHelp size={17} />
        <span>Panduan</span>
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="overlay" />
        <Dialog.Content className="dialog">
          <BookOpen className="text-accent" size={26} />
          <Dialog.Title>Panduan sumber</Dialog.Title>
          <Dialog.Description>
            Simpan alamat portal pengadaan dalam satu daftar.
          </Dialog.Description>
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
          <h3>Belum diperiksa</h3>
          <p>
            Alamat sudah disimpan. Aplikasi belum mengambil data tender dari
            portal tersebut.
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
  const [dark, setDark] = useState(
    () => localStorage.getItem("theme") === "dark",
  );
  const [compact, setCompact] = useState(false);
  const [open, setOpen] = useState(false);
  const theme = dark ? "Gunakan tema terang" : "Gunakan tema gelap";
  const nav = (
    <div className="nav-body">
      <div className="brand">
        <img src="/mark.svg" alt="" width="33" height="33" />
        <span>eProc</span>
      </div>
      <nav aria-label="Daftar sumber">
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
            onClick={() => setCompact(!compact)}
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
          <strong>Sumber</strong>
          <div className="grow" />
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
        </header>
        <main>{children}</main>
      </div>
    </div>
  );
}
