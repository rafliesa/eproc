import { notifySignedOut } from "@/lib/http";

const messages: Record<number, string> = {
  401: "Kata sandi tidak sesuai.",
  409: "Kata sandi belum dibuat. Jalankan make password di server.",
  422: "Masukkan kata sandi.",
  429: "Terlalu banyak percobaan. Coba lagi dalam 5 menit.",
};
const unavailable = "Layanan belum dapat dihubungi. Coba lagi.";

async function request(method: string, body?: string) {
  const response = await fetch("/api/session", {
    method,
    body,
    headers: body ? { "Content-Type": "application/json" } : undefined,
  }).catch(() => undefined);
  if (!response) throw new Error(unavailable);
  return response;
}

export async function readSession(): Promise<boolean> {
  const response = await request("GET");
  if (response.status === 401) return false;
  if (!response.ok) throw new Error(unavailable);
  return true;
}

export async function signIn(password: string): Promise<void> {
  const response = await request("POST", JSON.stringify({ password }));
  if (!response.ok) throw new Error(messages[response.status] ?? unavailable);
}

export async function signOut(): Promise<void> {
  const response = await request("DELETE");
  if (!response.ok) throw new Error("Belum berhasil keluar. Coba lagi.");
  notifySignedOut();
}
