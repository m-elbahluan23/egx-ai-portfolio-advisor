import "@/styles/globals.css";
import type { AppProps } from "next/app";
import { ToastContainer } from "@/components/Toast";
import ErrorBoundary from "@/components/ErrorBoundary";
import { LanguageProvider } from "@/lib/i18n";

export default function App({ Component, pageProps }: AppProps) {
  return (
    <ErrorBoundary>
      <LanguageProvider>
        <Component {...pageProps} />
        <ToastContainer />
      </LanguageProvider>
    </ErrorBoundary>
  );
}
