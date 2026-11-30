import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useState } from "react";
import { Hexagon, LogOut, Menu } from "lucide-react";
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useAuth } from "@/context/AuthContext";

export const LAST_PLAY_KEY = "irgs_last_playthrough";

const Link = ({ to, children, testid, onClick }) => (
  <NavLink to={to} data-testid={testid} onClick={onClick}
    className={({ isActive }) => `px-3 py-2 text-sm tracking-wide transition-colors ${isActive ? "text-gold" : "text-ash hover:text-parchment"}`}>
    {children}
  </NavLink>
);

const NavItems = ({ last, onPick, prefix = "nav" }) => (
  <>
    <Link to="/library" testid={`${prefix}-library-link`} onClick={onPick}>Library</Link>
    <Link to="/campaigns" testid={`${prefix}-campaigns-link`} onClick={onPick}>Campaigns</Link>
    {last && <Link to={`/play/${last}`} testid={`${prefix}-play-link`} onClick={onPick}>Play</Link>}
    {last && <Link to={`/chronicle/${last}`} testid={`${prefix}-chronicle-link`} onClick={onPick}>Chronicle</Link>}
    <Link to="/store" testid={`${prefix}-store-link`} onClick={onPick}>Store</Link>
    <Link to="/marketplace" testid={`${prefix}-marketplace-link`} onClick={onPick}>Marketplace</Link>
  </>
);

const MobileMenu = ({ last }) => {
  const [open, setOpen] = useState(false);
  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger className="md:hidden p-2 text-ash hover:text-gold" aria-label="Open menu" data-testid="nav-mobile-menu-button"><Menu size={20} /></SheetTrigger>
      <SheetContent side="left" className="bg-tome border-line w-64" data-testid="nav-mobile-menu">
        <SheetTitle className="font-heading tracking-[0.25em] text-gold text-sm mb-6">WORLDWARD</SheetTitle>
        <nav className="flex flex-col gap-1"><NavItems last={last} onPick={() => setOpen(false)} prefix="mobile-nav" /></nav>
      </SheetContent>
    </Sheet>
  );
};

export const AppShell = () => {
  const { user, signOut } = useAuth();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const last = pathname.match(/^\/(?:play|chronicle)\/([^/]+)/)?.[1] || localStorage.getItem(LAST_PLAY_KEY);

  return (
    <div className="min-h-screen bg-void grain">
      <header className="sticky top-0 z-40 backdrop-blur-xl bg-void/80 border-b border-line" data-testid="nav-header">
        <div className="mx-auto max-w-[1600px] h-16 px-4 sm:px-8 flex items-center gap-3 sm:gap-6">
          <NavLink to="/library" className="flex items-center gap-2 order-first md:order-none" data-testid="nav-logo-link">
            <Hexagon size={18} className="text-gold" />
            <span className="font-heading tracking-[0.25em] text-gold text-sm">WORLDWARD</span>
          </NavLink>
          <MobileMenu last={last} />
          <nav className="hidden md:flex items-center min-w-0 flex-1 whitespace-nowrap" data-testid="nav-links">
            <NavItems last={last} />
          </nav>
          <div className="ml-auto shrink-0">
            <DropdownMenu>
              <DropdownMenuTrigger className="flex items-center gap-2 rounded-full border border-line px-1 py-1 pr-3 hover:border-gold/50 transition-colors" data-testid="nav-user-profile-menu">
                {user?.picture ? (
                  <img src={user.picture} alt="" className="h-7 w-7 rounded-full" />
                ) : (
                  <span className="h-7 w-7 rounded-full bg-surface grid place-items-center font-heading text-gold text-xs">
                    {(user?.name || "?")[0]}
                  </span>
                )}
                <span className="text-sm text-ash hidden sm:inline" data-testid="nav-user-name">{user?.name}</span>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="bg-tome/95 backdrop-blur-md border-line">
                <DropdownMenuLabel className="text-xs text-dust">{user?.email}<span className="block font-mono text-[10px] mt-1" data-testid="nav-version-label">WorldWard 3.5.0 · Fulcrum Engine</span></DropdownMenuLabel>
                <DropdownMenuSeparator />
                <DropdownMenuItem onClick={() => navigate("/billing")} data-testid="nav-account-billing">Billing & invoices</DropdownMenuItem>
                <DropdownMenuItem onClick={() => navigate("/creator")} data-testid="nav-account-creator">Creator payouts</DropdownMenuItem>
                <DropdownMenuItem onClick={async () => { await signOut(); navigate("/login"); }} data-testid="nav-logout-button">
                  <LogOut size={14} className="mr-2" /> Sign out
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </div>
      </header>
      <main className="relative z-10"><Outlet /></main>
    </div>
  );
};
