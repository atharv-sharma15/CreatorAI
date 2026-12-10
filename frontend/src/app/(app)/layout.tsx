"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { Briefcase, LayoutDashboard, LogOut, MailCheck, Shield, UserCircle2 } from "lucide-react";
import { useAuth } from "@/components/providers";
import { Logo } from "@/components/Logo";
import { cn } from "@/lib/utils";

const BASE_NAV_ITEMS = [
  { href: "/dashboard", label: "Home", icon: LayoutDashboard },
  { href: "/collaborations", label: "Deals", icon: Briefcase },
  { href: "/followups", label: "Nudges", icon: MailCheck },
  { href: "/settings", label: "Account", icon: UserCircle2 },
];

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const { user, loading, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    }
  }, [loading, user, router]);

  if (loading || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <div className="animate-wobble rounded-xl border-2 border-ink bg-butter px-4 py-2 font-display text-sm font-extrabold shadow-pop">
          counting your money…
        </div>
      </div>
    );
  }

  const navItems = user.is_admin
    ? [...BASE_NAV_ITEMS, { href: "/admin", label: "Admin", icon: Shield }]
    : BASE_NAV_ITEMS;

  const initials = user.name
    .split(" ")
    .map((p) => p[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();

  return (
    <div className="flex min-h-screen flex-col md:flex-row">
      <aside className="flex w-full flex-col bg-ink text-paper md:sticky md:top-0 md:h-screen md:w-64 md:shrink-0">
        <div className="flex items-center justify-between px-5 py-5">
          <Logo dark />
        </div>

        <nav className="flex gap-2 overflow-x-auto px-3 pb-3 md:flex-1 md:flex-col md:gap-1.5 md:pb-0">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "flex items-center gap-3 whitespace-nowrap rounded-xl border-2 px-3.5 py-2.5 font-display text-[15px] font-bold transition-all",
                  active
                    ? "border-paper bg-paper text-ink shadow-[3px_3px_0_0_#ff5f1f]"
                    : "border-transparent text-paper/65 hover:bg-white/10 hover:text-paper"
                )}
              >
                <Icon className="h-[18px] w-[18px]" strokeWidth={2.4} />
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="hidden px-4 pb-3 md:block">
          <div className="-rotate-1 rounded-xl border-2 border-dashed border-paper/30 p-3 text-xs leading-relaxed text-paper/70">
            Chasing money is awkward. We write the nudge,{" "}
            <span className="font-bold text-butter">you press send.</span>
          </div>
        </div>

        <div className="flex items-center gap-3 border-t border-paper/10 px-4 py-4">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border-2 border-paper bg-lilac font-display text-sm font-extrabold text-ink">
            {initials}
          </div>
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-1.5">
              <span className="truncate text-sm font-bold">{user.name}</span>
              {user.is_admin && (
                <span className="rounded bg-butter px-1.5 py-0.5 text-[9px] font-extrabold uppercase text-ink">
                  Admin
                </span>
              )}
            </div>
            <div className="truncate text-[11px] text-paper/50">{user.email}</div>
          </div>
          <button
            type="button"
            onClick={() => {
              logout();
              router.replace("/login");
            }}
            title="Sign out"
            className="rounded-lg p-2 text-paper/60 transition-colors hover:bg-white/10 hover:text-tangerine"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </aside>

      <main className="min-w-0 flex-1 p-4 md:p-10">
        <div key={pathname} className="mx-auto max-w-6xl animate-rise">
          {children}
        </div>
      </main>
    </div>
  );
}
