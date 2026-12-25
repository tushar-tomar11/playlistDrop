import Link from "next/link";
import { Disc3 } from "lucide-react";
import { ThemeToggle } from "@/components/theme-toggle";

export function SiteHeader() {
  return (
    <header className="border-b-2 border-border bg-surface">
      <div className="retro-stripe h-1.5 w-full" aria-hidden />
      <div className="mx-auto flex h-16 max-w-5xl items-center justify-between px-4">
        <Link href="/" className="group flex items-center gap-3">
          <span className="inline-flex h-10 w-10 items-center justify-center rounded-lg border-2 border-foreground/20 bg-accent text-white shadow-[0_2px_0_rgba(0,0,0,0.28)] transition-transform group-hover:-rotate-6">
            <Disc3 className="h-5 w-5" aria-hidden />
          </span>
          <div className="leading-tight">
            <span className="font-display block text-xl tracking-wide text-foreground">
              PlaylistDrop
            </span>
            <span className="block font-mono text-[10px] font-medium tracking-[0.18em] text-teal uppercase">
              Retro Indian Edition · Hi-Fi Stereo
            </span>
          </div>
        </Link>
        <div className="flex items-center gap-3">
          <span className="hidden rounded border border-border bg-surface-elevated px-2.5 py-1 font-mono text-[11px] font-medium tracking-wider text-muted uppercase sm:inline-block">
            SIDE A · C-90
          </span>
          <ThemeToggle />
        </div>
      </div>
    </header>
  );
}
