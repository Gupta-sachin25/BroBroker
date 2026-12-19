import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link, NavLink, useLocation } from "react-router-dom";
import {
  BarChart3,
  Bookmark,
  Columns2,
  Handshake,
  Home,
  IndianRupee,
  MapPin,
  Menu,
  Sparkles,
  User as UserIcon,
  X,
} from "lucide-react";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Toaster } from "@/components/ui/sonner";
import { toast } from "sonner";
import { apiPost } from "@/lib/api";
import { authStore, errMsg, useAuth, type User } from "@/lib/bz";
import { queryClient } from "@/lib/queryClient";
import { ErrorDoodle, FooterSkyline, LogoMark, MascotBot } from "@/components/doodles";

const NAV = [
  { to: "/", label: "Home", match: ["/", "/about"], Icon: Home },
  { to: "/valuation", label: "Valuation", match: ["/valuation", "/invest"], Icon: IndianRupee },
  { to: "/market", label: "Market", match: ["/market", "/advanced"], Icon: BarChart3 },
  { to: "/map", label: "Map", match: ["/map"], Icon: MapPin },
  { to: "/compare", label: "Compare", match: ["/compare"], Icon: Columns2 },
  { to: "/assistant", label: "AI assistant", match: ["/assistant"], Icon: Sparkles },
  { to: "/negotiate", label: "Negotiate", match: ["/negotiate"], Icon: Handshake },
  { to: "/saved", label: "Saved", match: ["/saved", "/checklist"], Icon: Bookmark },
] as const;

export function Card({ children, className = "", testid }: { children: ReactNode; className?: string; testid?: string }) {
  return <section className={`bz-card ${className}`} data-testid={testid}>{children}</section>;
}
export function Skel({ h = 16, className = "" }: { h?: number; className?: string }) {
  return <div className={`bz-skel ${className}`} style={{ height: h }} aria-hidden />;
}
export function SlowNotice({ show }: { show: boolean }) {
  return show ? (
    <div className="bz-info flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm" role="status" data-testid="slow-notice">
      <MascotBot className="h-7 w-7 shrink-0" />
      <span>Waking the service, this can take up to a minute.</span>
    </div>
  ) : null;
}
export function ErrorBox({ msg, testid = "error-box" }: { msg: string; testid?: string }) {
  return (
    <div className="flex items-center gap-3 rounded-xl border border-red-300 bg-[#FEE2E2] px-4 py-3 text-sm text-[#B91C1C]" role="alert" data-testid={testid}>
      <ErrorDoodle className="h-8 w-10 shrink-0" />
      <span>{msg}</span>
    </div>
  );
}

function BrandLogo() {
  return (
    <span className="inline-flex items-center gap-2.5">
      <span className="bz-logo-tile inline-flex">
        <LogoMark className="h-9 w-9 shrink-0" />
      </span>
      <span className="font-[family-name:var(--font-heading)] text-[18px] font-extrabold tracking-tight text-[#1E2A4A]">
        Bro<span className="text-[#B45309]">Broker</span>
      </span>
    </span>
  );
}

function AuthModal() {
  const { modalOpen } = useAuth();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setErr("");
    if (password.length < 8) { setErr("Password must be at least 8 characters."); return; }
    setBusy(true);
    try {
      const body = mode === "register" ? { email, password, ...(name ? { name } : {}) } : { email, password };
      const r = await apiPost<{ token: string; user: User }>(`/auth/${mode}`, body);
      queryClient.clear();
      authStore.signIn(r.token, r.user);
      toast.success(mode === "register" ? "Account created" : "Logged in");
      setPassword("");
    } catch (ex) {
      setErr(errMsg(ex));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog open={modalOpen} onOpenChange={(o) => (o ? authStore.openModal() : authStore.closeModal())}>
      <DialogContent data-testid="auth-modal" className="max-w-md border border-[#F0DCC0] bg-[#FFFDF8]">
        <DialogHeader>
          <DialogTitle className="text-[#2B1D0E]">{mode === "login" ? "Log in" : "Create an account"}</DialogTitle>
          <DialogDescription className="text-[#7A6650]">Save estimates, set alerts and keep a checklist per property.</DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="space-y-3">
          {mode === "register" && (
            <div><label className="bz-label" htmlFor="auth-name">Name (optional)</label>
              <input id="auth-name" className="bz-input" value={name} onChange={(e) => setName(e.target.value)} data-testid="auth-name-input" /></div>
          )}
          <div><label className="bz-label" htmlFor="auth-email">Email</label>
            <input id="auth-email" type="email" required className="bz-input" value={email} onChange={(e) => setEmail(e.target.value)} data-testid="auth-email-input" /></div>
          <div><label className="bz-label" htmlFor="auth-pass">Password (min 8 characters)</label>
            <input id="auth-pass" type="password" required minLength={8} className="bz-input" value={password} onChange={(e) => setPassword(e.target.value)} data-testid="auth-password-input" /></div>
          {err && <ErrorBox msg={err} testid="auth-error" />}
          <button className="bz-btn bz-btn-primary w-full" disabled={busy} data-testid="auth-submit-button">{busy ? "Please wait…" : mode === "login" ? "Log in" : "Create account"}</button>
          <button type="button" className="min-h-[44px] w-full text-sm font-semibold text-[#B45309] underline-offset-2 hover:underline" onClick={() => { setMode(mode === "login" ? "register" : "login"); setErr(""); }} data-testid="auth-switch-mode">
            {mode === "login" ? "New here? Create an account" : "Already registered? Log in"}
          </button>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export default function Layout({ children }: { children: ReactNode }) {
  const { pathname } = useLocation();
  const { user } = useAuth();
  const [logoutOpen, setLogoutOpen] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const [progress, setProgress] = useState(0);
  const navRef = useRef<HTMLElement>(null);
  const drawerRef = useRef<HTMLDivElement>(null);
  const [pill, setPill] = useState({ x: 0, w: 0, show: false });
  const active = NAV.find((n) => n.match.includes(pathname))?.to;
  const initial = (user?.name?.trim() || user?.email?.trim() || "")[0]?.toUpperCase() || "";

  useEffect(() => {
    const sync = () => { document.documentElement.dataset.tabHidden = document.hidden ? "true" : "false"; };
    sync();
    document.addEventListener("visibilitychange", sync);
    return () => document.removeEventListener("visibilitychange", sync);
  }, []);

  useEffect(() => {
    const onScroll = () => {
      const y = window.scrollY;
      setScrolled(y > 24);
      const max = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
      setProgress(Math.min(1, Math.max(0, y / max)));
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => { setDrawerOpen(false); }, [pathname]);

  // Body scroll lock + Esc close + focus trap for mobile drawer
  useEffect(() => {
    if (!drawerOpen) return;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const panel = drawerRef.current;
    panel?.querySelector<HTMLElement>("button, a")?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") { setDrawerOpen(false); return; }
      if (e.key === "Tab" && panel) {
        const els = panel.querySelectorAll<HTMLElement>("a[href], button:not([disabled])");
        if (!els.length) return;
        const first = els[0], last = els[els.length - 1];
        if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
        else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
      }
    };
    document.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = prevOverflow;
      document.removeEventListener("keydown", onKey);
    };
  }, [drawerOpen]);

  // Sliding active highlight pill
  useEffect(() => {
    const nav = navRef.current;
    if (!nav) return;
    const update = () => {
      const el = nav.querySelector<HTMLAnchorElement>("a.active");
      if (!el) { setPill((p) => ({ ...p, show: false })); return; }
      setPill({ x: el.offsetLeft, w: el.offsetWidth, show: true });
    };
    const raf = requestAnimationFrame(update);
    window.addEventListener("resize", update);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", update);
    };
  }, [active, pathname]);

  return (
    <div className="relative flex min-h-screen flex-col">
      <div className="bz-bg-stage" aria-hidden />

      <div className="sticky top-0 z-40 px-4 pt-3">
        <header
          className="bz-nav-drop mx-auto max-w-[1240px] rounded-full border border-[#F0DCC0]/90 bg-[#FFF8EC]/80 backdrop-blur-xl"
          style={{
            boxShadow: scrolled
              ? "0 14px 36px rgba(180,120,40,0.24)"
              : "0 10px 30px rgba(180,120,40,0.18)",
            transition: "box-shadow 220ms cubic-bezier(.2,.8,.2,1), height 220ms cubic-bezier(.2,.8,.2,1)",
          }}
        >
          <div
            className="flex items-center justify-between gap-2 px-3 sm:px-4"
            style={{
              height: scrolled ? 56 : 68,
              transition: "height 220ms cubic-bezier(.2,.8,.2,1)",
            }}
          >
            <Link to="/" className="bz-logo-link shrink-0 rounded-full px-1 py-1" data-testid="brand-home-link">
              <BrandLogo />
            </Link>

            {/* Centre pill tabs (shown >= 900px) */}
            <nav
              ref={navRef}
              className="bz-nav relative hidden min-w-0 items-center gap-0.5 rounded-full bg-[#FFFDF8]/70 p-1 ring-1 ring-[#F0DCC0]/70 min-[900px]:flex"
              aria-label="Main"
            >
              <span
                aria-hidden
                className="pointer-events-none absolute bottom-1 left-0 top-1 rounded-full bg-gradient-to-r from-[#FACC89] to-[#F59E0B] shadow-[0_4px_14px_rgba(245,158,11,0.34)]"
                style={{
                  transform: `translate3d(${pill.x}px, 0, 0)`,
                  width: pill.w,
                  opacity: pill.show ? 1 : 0,
                  transition: "transform 250ms cubic-bezier(.2,.8,.2,1), width 250ms cubic-bezier(.2,.8,.2,1), opacity 180ms ease",
                }}
              />
              {NAV.map((n) => {
                const Icon = n.Icon;
                const isAct = active === n.to;
                return (
                  <NavLink
                    key={n.to}
                    to={n.to}
                    end
                    title={n.label}
                    aria-label={n.label}
                    className={() => `bz-nav-pill ${isAct ? "active" : ""}`}
                    data-testid={`nav-${n.label.toLowerCase().replace(/\s+/g, "-")}`}
                  >
                    <Icon className="bz-nav-icon h-4 w-4 shrink-0" />
                    <span className={isAct ? "inline" : "hidden min-[1200px]:inline"}>{n.label}</span>
                  </NavLink>
                );
              })}
            </nav>

            {/* Right actions */}
            <div className="flex shrink-0 items-center gap-2">
              <Link
                to="/valuation"
                className="bz-btn bz-btn-primary hidden min-h-[38px] rounded-full px-4 text-[13.5px] min-[900px]:inline-flex"
                data-testid="nav-estimate-button"
              >
                Estimate price
              </Link>
              <Link
                to="/valuation"
                className="bz-btn bz-btn-primary inline-flex min-h-[44px] w-[44px] rounded-full p-0 min-[900px]:hidden"
                aria-label="Estimate price"
                title="Estimate price"
              >
                <IndianRupee className="h-4 w-4" />
              </Link>

              {user ? (
                <button
                  type="button"
                  className="bz-btn hidden min-h-[38px] gap-2 rounded-full bg-[#1E2A4A] px-3.5 text-[13.5px] font-semibold text-white hover:bg-[#27365E] min-[900px]:inline-flex"
                  onClick={() => setLogoutOpen(true)}
                  data-testid="nav-logout-button"
                >
                  <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-[#FACC89] text-xs font-bold text-[#1E2A4A]">
                    {initial || <UserIcon className="h-3.5 w-3.5" />}
                  </span>
                  <span>Log out</span>
                </button>
              ) : (
                <button
                  type="button"
                  className="bz-btn bz-btn-ghost hidden min-h-[38px] rounded-full px-4 text-[13.5px] min-[900px]:inline-flex"
                  onClick={authStore.openModal}
                  data-testid="nav-login-button"
                >
                  Log in
                </button>
              )}

              <button
                type="button"
                className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded-full border border-[#E6CEAB] bg-white text-[#1E2A4A] shadow-sm transition-colors hover:bg-[#FEF3C7] min-[900px]:hidden"
                aria-label={drawerOpen ? "Close menu" : "Open menu"}
                aria-expanded={drawerOpen}
                onClick={() => setDrawerOpen((o) => !o)}
                data-testid="nav-mobile-menu-button"
              >
                {drawerOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
              </button>
            </div>
          </div>

          {/* Thin scroll-progress bar */}
          <div className="mx-6 h-[2px] overflow-hidden rounded-full" aria-hidden>
            <div
              className="h-full origin-left bg-gradient-to-r from-[#F59E0B] to-[#F97316]"
              style={{ transform: `scaleX(${progress})` }}
            />
          </div>
        </header>
      </div>

      {/* Mobile slide-in glass drawer (< 900px) */}
      {drawerOpen && (
        <div className="fixed inset-0 z-50 min-[900px]:hidden" role="dialog" aria-modal="true" aria-label="Navigation menu" data-testid="nav-mobile-drawer">
          <div className="bz-drawer-backdrop fixed inset-0 bg-[#1E2A4A]/40 backdrop-blur-[2px]" onClick={() => setDrawerOpen(false)} />
          <div
            ref={drawerRef}
            className="bz-drawer-panel fixed inset-y-0 right-0 flex w-[min(320px,86vw)] flex-col border-l border-[#F0DCC0] bg-[#FFF8EC]/95 shadow-2xl backdrop-blur-xl"
          >
            <div className="flex items-center justify-between border-b border-[#F0DCC0] px-5 py-4">
              <BrandLogo />
              <button
                type="button"
                className="inline-flex h-11 w-11 items-center justify-center rounded-full border border-[#E6CEAB] bg-white text-[#1E2A4A]"
                aria-label="Close menu"
                onClick={() => setDrawerOpen(false)}
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <nav className="flex-1 space-y-1.5 overflow-y-auto px-4 py-4" aria-label="Mobile">
              {NAV.map((n, i) => {
                const Icon = n.Icon;
                const isAct = active === n.to;
                return (
                  <Link
                    key={n.to}
                    to={n.to}
                    style={{ animationDelay: `${i * 40}ms` }}
                    className={`bz-rise flex min-h-[48px] items-center gap-3 rounded-2xl px-4 text-[15px] font-semibold transition-colors ${
                      isAct
                        ? "bg-gradient-to-r from-[#FACC89] to-[#F59E0B] text-[#2B1D0E] shadow-sm"
                        : "text-[#4A3A28] hover:bg-[#FEF3C7]"
                    }`}
                  >
                    <Icon className="h-5 w-5 shrink-0" />
                    <span>{n.label}</span>
                  </Link>
                );
              })}
            </nav>

            <div className="border-t border-[#F0DCC0] px-4 pt-3">
              {user ? (
                <button
                  type="button"
                  className="bz-btn mb-3 w-full gap-2 rounded-full bg-[#1E2A4A] text-white"
                  onClick={() => { setDrawerOpen(false); setLogoutOpen(true); }}
                >
                  <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-[#FACC89] text-xs font-bold text-[#1E2A4A]">
                    {initial || <UserIcon className="h-3.5 w-3.5" />}
                  </span>
                  <span>Log out</span>
                </button>
              ) : (
                <button
                  type="button"
                  className="bz-btn bz-btn-primary mb-3 w-full rounded-full"
                  onClick={() => { setDrawerOpen(false); authStore.openModal(); }}
                >
                  Log in
                </button>
              )}
              <div className="-mx-4 overflow-hidden opacity-60">
                <FooterSkyline />
              </div>
            </div>
          </div>
        </div>
      )}

      <main className="relative z-10 flex-1 pb-10 pt-6">{children}</main>

      <footer className="relative z-10 bg-[#1E2A4A] text-sm text-[#E2E8F0]" data-testid="site-footer">
        <FooterSkyline />
        <div className="bz-wrap flex flex-wrap items-center justify-between gap-3 py-4">
          <span>Asking-price data · Estimates only · Not an official valuation or legal advice</span>
          <Link to="/about" className="font-semibold text-[#FACC89] hover:underline" data-testid="footer-about-link">About the data &amp; limits</Link>
        </div>
      </footer>

      <AuthModal />
      <Dialog open={logoutOpen} onOpenChange={setLogoutOpen}>
        <DialogContent data-testid="logout-confirm-dialog" className="max-w-sm border border-[#F0DCC0] bg-[#FFFDF8]">
          <DialogHeader>
            <DialogTitle className="text-[#2B1D0E]">Log out</DialogTitle>
            <DialogDescription className="text-[#7A6650]">Are you sure you want to log out?</DialogDescription>
          </DialogHeader>
          <DialogFooter className="border-[#F0DCC0] bg-[#FFF8EC]">
            <button type="button" className="bz-btn bz-btn-ghost" onClick={() => setLogoutOpen(false)} data-testid="logout-cancel-button">Cancel</button>
            <button type="button" className="bz-btn bz-btn-primary" onClick={() => { setLogoutOpen(false); authStore.signOut(); queryClient.clear(); toast("Logged out"); }} data-testid="logout-confirm-button">Logout</button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
      <Toaster position="bottom-right" />
    </div>
  );
}
