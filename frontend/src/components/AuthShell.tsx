import { Logo } from "@/components/Logo";

export function AuthShell({ children }: { children: React.ReactNode }) {
  return (
    <div className="grid min-h-screen lg:grid-cols-[1.05fr_1fr]">
      {/* Left: poster panel */}
      <div className="relative hidden overflow-hidden bg-ink p-12 text-paper lg:flex lg:flex-col lg:justify-between">
        <Logo dark />

        <div className="relative z-10 max-w-lg">
          <h1 className="font-display text-[3.4rem] font-extrabold leading-[1.02] tracking-tight">
            Get paid for the work you{" "}
            <span className="underline decoration-tangerine decoration-[6px] underline-offset-[6px]">
              already did.
            </span>
          </h1>
          <p className="mt-6 max-w-md text-base leading-relaxed text-paper/70">
            Log every brand deal, see who&apos;s running late, and send a polite nudge that sounds like you.
            It only goes out when you say so.
          </p>
        </div>

        {/* Sticker stack */}
        <div className="relative h-72">
          <div className="absolute left-0 top-2 w-64 -rotate-3 animate-wobble rounded-2xl border-2 border-paper bg-white p-4 text-ink shadow-[5px_5px_0_0_#ff5f1f]">
            <div className="flex items-center justify-between text-[11px] font-extrabold uppercase tracking-wide">
              <span>Boat × Reel + 2 stories</span>
              <span className="rounded-full border-2 border-ink bg-tangerine px-2 py-0.5 text-white">5d late</span>
            </div>
            <div className="num mt-3 text-3xl font-medium">₹50,000</div>
            <div className="mt-2 h-2 overflow-hidden rounded-full border-2 border-ink bg-white">
              <div className="h-full w-3/5 bg-mint" />
            </div>
            <div className="mt-1.5 text-[11px] font-bold text-slate-600">₹30,000 in · ₹20,000 to go</div>
          </div>

          <div className="absolute left-52 top-24 w-60 rotate-3 rounded-2xl border-2 border-paper bg-butter p-4 text-ink shadow-[5px_5px_0_0_#f4eee1]">
            <div className="text-[11px] font-extrabold uppercase tracking-wide">Draft ready</div>
            <p className="mt-1.5 text-sm font-medium leading-snug">
              &ldquo;Hi Rahul, quick check-in on the Boat payment — could you share a release date?&rdquo;
            </p>
            <div className="mt-2.5 inline-block rounded-lg border-2 border-ink bg-ink px-2.5 py-1 text-[11px] font-extrabold text-paper">
              Approve &amp; send
            </div>
          </div>

          <div className="absolute left-4 top-48 w-56 -rotate-2 rounded-2xl border-2 border-paper bg-mint p-3.5 text-ink shadow-[5px_5px_0_0_#f4eee1]">
            <div className="text-[11px] font-extrabold uppercase tracking-wide">Payment landed</div>
            <div className="num mt-1 text-xl font-medium">+ ₹20,000</div>
            <div className="text-[11px] font-bold text-ink/60">UTR889912345 · marked paid</div>
          </div>
        </div>
      </div>

      {/* Right: form */}
      <div className="flex items-center justify-center p-5 sm:p-10">
        <div className="w-full max-w-md animate-rise">
          <Logo className="mb-8 lg:hidden" />
          {children}
        </div>
      </div>
    </div>
  );
}
