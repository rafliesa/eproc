import "@fontsource-variable/inter";
import "./styles.css";
import { StrictMode, Suspense, lazy } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { SessionGate } from "./features/session/SessionGate";
import { SourcesPage } from "./features/sources/SourcesPage";

const TendersPage = lazy(() => import("./features/tenders/TendersPage"));
const OpportunitiesPage = lazy(
  () => import("./features/tenders/OpportunitiesPage"),
);
const SettingsPage = lazy(() => import("./features/settings/SettingsPage"));
const TenderPage = lazy(() => import("./features/tenders/TenderPage"));

const client = new QueryClient({
  defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } },
});
createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={client}>
      <SessionGate>
        <BrowserRouter>
          <Suspense
            fallback={
              <p role="status" className="no-results">
                Memuat halaman…
              </p>
            }
          >
            <Routes>
              <Route path="/peluang" element={<OpportunitiesPage />} />
              <Route path="/pengaturan" element={<SettingsPage />} />
              <Route path="/tenders" element={<TendersPage />} />
              <Route path="/tenders/:id" element={<TenderPage />} />
              <Route path="*" element={<SourcesPage />} />
            </Routes>
          </Suspense>
        </BrowserRouter>
      </SessionGate>
    </QueryClientProvider>
  </StrictMode>,
);
