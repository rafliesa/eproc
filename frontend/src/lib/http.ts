const SIGNED_OUT = "eproc:signed-out";

export function notifySignedOut() {
  window.dispatchEvent(new Event(SIGNED_OUT));
}

export function onSignedOut(listener: () => void) {
  window.addEventListener(SIGNED_OUT, listener);
  return () => window.removeEventListener(SIGNED_OUT, listener);
}

/** Fetch application data and return to the sign-in page when the session ends. */
export async function apiFetch(...request: Parameters<typeof fetch>) {
  const response = await fetch(...request);
  if (response.status === 401) notifySignedOut();
  return response;
}
