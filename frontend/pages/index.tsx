import { useEffect } from "react";
import { useRouter } from "next/router";
import { api, type User } from "@/lib/api";

// Start page: first-time users answer the questions, everyone else goes to the dashboard.
export default function Home() {
  const router = useRouter();
  useEffect(() => {
    api.get<{ user: User }>("/api/user")
      .then(({ user }) => router.replace(user.onboarded ? "/dashboard" : "/onboarding"))
      .catch(() => router.replace("/onboarding"));
  }, [router]);
  return null;
}
