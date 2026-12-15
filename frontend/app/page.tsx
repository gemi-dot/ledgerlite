"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { api, getToken, homeFor, type Me } from "@/lib/api";

// "/" just sends each user to the right place for their role.
export default function Home() {
  const router = useRouter();

  useEffect(() => {
    if (!getToken()) {
      router.replace("/login");
      return;
    }
    api<Me>("/api/me/")
      .then((me) => router.replace(homeFor(me.role)))
      .catch(() => router.replace("/login"));
  }, [router]);

  return <main className="p-8 text-sm text-slate-500">Loading…</main>;
}
