import Link from "next/link";
import { useRouter } from "next/router";
import { useEffect, useState, type ReactNode } from "react";
import { Languages, LayoutDashboard, Wallet, Users, FileBarChart, Globe, TriangleAlert } from "lucide-react";
import { api, type User } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

// Page frame: top menu, language switch and the disclaimer.
// Until the start-up questions are answered, every page sends the user to /onboarding.
export default function Layout({ children }: { children: ReactNode }) {
  const router = useRouter();
  const { m, lang, setLang } = useI18n();
  const [ready, setReady] = useState(false);

  useEffect(() => {
    api.get<{ user: User }>("/api/user").then(({ user }) => {
      if (!user.onboarded) {
        router.replace("/onboarding");
        return;
      }
      if (lang === null && user.language) setLang(user.language);
      setReady(true);
    }).catch(() => setReady(true));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const switchLanguage = () => {
    const next = lang === "ar" ? "en" : "ar";
    setLang(next);
    api.send("PUT", "/api/user", { language: next }).catch(() => undefined);
  };

  const links = [
    { href: "/dashboard", label: m.nav.dashboard, icon: LayoutDashboard },
    { href: "/accounts", label: m.nav.accounts, icon: Wallet },
    { href: "/advisor-team", label: m.nav.advisors, icon: Users },
    { href: "/analysis", label: m.nav.analysis, icon: FileBarChart },
    { href: "/research", label: m.nav.research, icon: Globe },
  ];

  return (
    <div className="min-h-screen bg-gray-50 flex flex-col">
      <nav className="bg-white border-b border-gray-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-wrap items-center justify-between gap-3 py-3">
          <Link href="/dashboard" className="text-xl font-bold text-dark">
            {m.appName} <span className="text-primary font-semibold">{m.appTagline}</span>
          </Link>
          <div className="flex flex-wrap items-center gap-1">
            {links.map(({ href, label, icon: Icon }) => {
              const active = router.pathname === href || router.pathname.startsWith(href + "/");
              return (
                <Link
                  key={href}
                  href={href}
                  className={`inline-flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                    active ? "bg-primary/10 text-primary" : "text-gray-600 hover:bg-gray-100 hover:text-dark"
                  }`}
                >
                  <Icon className="h-4 w-4" aria-hidden="true" />
                  {label}
                </Link>
              );
            })}
            <button
              onClick={switchLanguage}
              className="ms-2 inline-flex items-center gap-2 rounded-lg border border-gray-300 px-3 py-2 text-sm font-medium text-gray-700 hover:bg-gray-100"
            >
              <Languages className="h-4 w-4" aria-hidden="true" />
              {m.switchTo}
            </button>
          </div>
        </div>
      </nav>

      <main className="flex-1">
        {ready ? children : <p className="p-8 text-center text-gray-500">{m.loading}</p>}
      </main>

      <footer className="bg-white border-t border-gray-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-5">
          <div className="flex items-start gap-3 rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
            <TriangleAlert className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
            <p><strong>{m.disclaimerTitle}: </strong>{m.disclaimer}</p>
          </div>
        </div>
      </footer>
    </div>
  );
}
