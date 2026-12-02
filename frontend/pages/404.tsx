import Link from "next/link";
import Head from "next/head";
import { useI18n } from "@/lib/i18n";

export default function Custom404() {
  const { lang } = useI18n();
  const ar = lang === "ar";
  return (
    <>
      <Head><title>404</title></Head>
      <div className="flex min-h-screen items-center justify-center bg-gray-50 px-4">
        <div className="text-center">
          <h1 className="mb-4 text-6xl font-bold text-primary">404</h1>
          <h2 className="mb-4 text-2xl font-semibold text-dark">{ar ? "الصفحة غير موجودة" : "Page not found"}</h2>
          <Link href="/dashboard" className="inline-block rounded-lg bg-primary px-6 py-3 text-white hover:bg-blue-600">
            {ar ? "العودة إلى الرئيسية" : "Back to the dashboard"}
          </Link>
        </div>
      </div>
    </>
  );
}
