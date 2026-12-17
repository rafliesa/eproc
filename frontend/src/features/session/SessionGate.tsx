import { useEffect, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { onSignedOut } from "@/lib/http";
import { readSession } from "./api";
import { SignIn } from "./SignIn";
import "./session.css";

const key = ["session"];

export function SessionGate({ children }: { children: ReactNode }) {
  const client = useQueryClient();
  const session = useQuery({ queryKey: key, queryFn: readSession });
  useEffect(
    () =>
      onSignedOut(() => {
        // Remove stored tenders before another person can use this browser tab.
        client.removeQueries({
          predicate: ({ queryKey }) => queryKey[0] !== key[0],
        });
        client.setQueryData(key, false);
      }),
    [client],
  );
  if (session.data) return children;
  return (
    <div
      className="session-page"
      data-theme={localStorage.getItem("theme") === "dark" ? "dark" : "light"}
    >
      {session.isPending ? (
        <p role="status">Memeriksa sesi…</p>
      ) : session.isError ? (
        <div className="session-card" role="alert">
          <p>{session.error.message}</p>
          <button className="secondary" onClick={() => void session.refetch()}>
            Coba lagi
          </button>
        </div>
      ) : (
        <SignIn onSuccess={() => client.setQueryData(key, true)} />
      )}
    </div>
  );
}
