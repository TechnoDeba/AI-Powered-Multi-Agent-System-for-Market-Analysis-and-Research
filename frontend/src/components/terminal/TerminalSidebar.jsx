/**
 * TerminalSidebar.jsx
 * Premium Financial Terminal Sidebar for SAI ANALYSIS.
 *
 * Dynamically generated from the central agent registry:
 * - Platform Workspaces: Terminal Overview, Watchlist, Research Archive
 * - Categorized Autonomous AI Agents: Data Intelligence, Financial Analysis, Market Analysis,
 *   Market Intelligence, Risk Intelligence, Orchestration
 * - Expandable / collapsible category groups
 * - Visual status badges: Green "Active" and Amber "Planned"
 * - Stable workspace/agent IDs for active highlighting and navigation routing
 * - Engine status card & user profile with authenticated sign-out
 */

import React, { useEffect, useState } from 'react';
import {
  TrendingUp,
  LayoutDashboard,
  Bookmark,
  History,
  Database,
  CandlestickChart,
  Newspaper,
  ShieldAlert,
  Cpu,
  BarChart2,
  LogOut,
  Sliders,
  Search,
  FileText,
  Menu,
  X,
} from 'lucide-react';
import {
  AGENT_REGISTRY,
  getAllPlatformWorkspaces,
} from '../../config/agentRegistry';

// Safe icon dictionary mapping registry icon names to Lucide icon components
const ICON_MAP = {
  TrendingUp,
  LayoutDashboard,
  Bookmark,
  History,
  Database,
  CandlestickChart,
  Newspaper,
  ShieldAlert,
  Cpu,
  BarChart2,
  Sliders,
  Search,
  FileText,
};

const getIcon = (iconName, fallback = Cpu) => {
  if (!iconName) return fallback;
  return ICON_MAP[iconName] || fallback;
};

export default function TerminalSidebar({
  activeWorkspace = 'overview',
  onSelectWorkspace = () => {},
  user = {},
  onLogout = () => {},
  watchlistCount = 0,
  historyCount = 0,
}) {
  const workspaces = getAllPlatformWorkspaces();
  const [mobileOpen, setMobileOpen] = useState(false);

  const activeWsItem =
    workspaces.find((ws) => ws.id === activeWorkspace) ||
    AGENT_REGISTRY.find((ag) => ag.id === activeWorkspace);
  const activeLabel = activeWsItem?.shortName || activeWsItem?.name || 'Terminal Overview';

  useEffect(() => {
    if (!mobileOpen) return;
    const onKeyDown = (e) => {
      if (e.key === 'Escape') setMobileOpen(false);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [mobileOpen]);

  const handleSelect = (id) => {
    onSelectWorkspace(id);
    setMobileOpen(false);
  };

  const renderNavContent = () => (
    <>
      {/* ── Dynamic Scrollable Navigation Body ── */}
      <div className="flex-1 overflow-y-auto min-h-0 px-3 py-3 space-y-4">
        {/* ── Platform Workspaces Section ── */}
        <div className="space-y-1">
          <div className="px-2 pb-1.5 flex items-center justify-between">
            <span className="text-[10px] font-mono uppercase font-semibold text-zinc-500 tracking-wider">
              Workspaces
            </span>
            <span className="text-[9px] font-mono text-zinc-600">Core</span>
          </div>

          <div className="space-y-0.5">
            {workspaces.map((ws) => {
              const IconComponent = getIcon(ws.icon, LayoutDashboard);
              const isActive = activeWorkspace === ws.id;
              const countBadge =
                ws.id === 'watchlist'
                  ? watchlistCount
                  : ws.id === 'history'
                  ? historyCount
                  : null;

              return (
                <button
                  key={ws.id}
                  type="button"
                  onClick={() => handleSelect(ws.id)}
                  aria-current={isActive ? 'page' : undefined}
                  className={`w-full flex items-center justify-between px-3 py-2 rounded-xl text-xs transition-all text-left ${
                    isActive
                      ? 'bg-blue-600 text-white font-semibold shadow-[4px_4px_12px_rgba(37,99,235,0.3),-2px_-2px_8px_#ffffff]'
                      : 'text-slate-600 hover:text-slate-900 hover:bg-white/60 font-medium'
                  }`}
                  title={ws.description}
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    <IconComponent
                      className={`h-4 w-4 shrink-0 ${
                        isActive ? 'text-white' : 'text-slate-500'
                      }`}
                    />
                    <span className="truncate">{ws.name}</span>
                  </div>

                  {countBadge !== null && countBadge > 0 && (
                    <span className={`text-[11px] font-mono px-2 py-0.5 rounded-full shrink-0 ${
                      isActive ? 'bg-white/20 text-white' : 'bg-slate-200/80 text-slate-700'
                    }`}>
                      {countBadge}
                    </span>
                  )}
                  {isActive && countBadge === null && (
                    <span className="h-1.5 w-1.5 rounded-full bg-white shrink-0" />
                  )}
                </button>
              );
            })}
          </div>
        </div>

        {/* ── Visual Section Divider ── */}
        <div className="h-px bg-slate-300/70 mx-1" />

        {/* ── Direct Agent Navigation List ── */}
        <div className="space-y-1">
          {AGENT_REGISTRY.map((agent) => {
            const AgentIcon = getIcon(agent.icon, Cpu);
            const isActive = activeWorkspace === agent.id;
            const isLive = agent.status === 'active';

            return (
              <button
                key={agent.id}
                type="button"
                onClick={() => handleSelect(agent.id)}
                aria-current={isActive ? 'page' : undefined}
                className={`w-full flex items-center justify-between px-3 py-2 rounded-xl text-xs transition-all text-left ${
                  isActive
                    ? 'bg-blue-600 text-white font-semibold shadow-[3px_3px_10px_rgba(37,99,235,0.28)]'
                    : 'text-slate-700 hover:text-slate-900 hover:bg-white/70 font-medium'
                }`}
                title={agent.description}
              >
                <div className="flex items-center gap-2.5 min-w-0">
                  <AgentIcon
                    className={`h-4 w-4 shrink-0 ${
                      isActive ? 'text-white' : 'text-slate-600'
                    }`}
                  />
                  <span className="truncate text-xs">
                    {agent.shortName || agent.name}
                  </span>
                </div>
                <span
                  className={`text-[10px] font-mono uppercase tracking-wider px-1.5 py-0.5 rounded font-semibold shrink-0 ml-1.5 ${
                    isActive
                      ? 'bg-white/20 text-white'
                      : isLive
                      ? 'bg-teal-50 text-teal-700 border border-teal-200'
                      : 'bg-amber-50 text-amber-700 border border-amber-200'
                  }`}
                >
                  {isLive ? 'Active' : 'Planned'}
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {/* ── Clean Sidebar Footer (User Profile & Logout Only) ── */}
      <div className="p-3 border-t border-slate-200/80 shrink-0 bg-[#eef2f7]">
        <div className="flex items-center justify-between p-2.5 rounded-2xl neu-inset">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-600 text-white text-xs font-bold font-mono shrink-0">
              {user.full_name?.charAt(0) || 'U'}
            </div>
            <div className="min-w-0">
              <p className="text-xs font-bold text-slate-900 truncate leading-tight">
                {user.full_name || 'User'}
              </p>
              <p className="text-[11px] text-slate-600 font-mono truncate">
                {user.email || 'user@example.com'}
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onLogout}
            className="p-2 text-slate-600 hover:text-red-600 hover:bg-white/80 rounded-xl transition-colors"
            title="Sign Out"
            aria-label="Sign Out"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>
    </>
  );

  return (
    <>
      {/* ── Compact Mobile Top Navigation Bar (< md) ── */}
      <div className="md:hidden sticky top-0 z-40 w-full flex items-center justify-between gap-3 px-4 py-3 bg-[#eef2f7] border-b border-slate-200/90 shadow-[0_4px_12px_rgba(180,192,210,0.3)] select-none">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-blue-600 text-white font-bold shadow-[2px_2px_8px_rgba(37,99,235,0.28)] shrink-0">
            <TrendingUp className="h-4 w-4" />
          </div>
          <div className="flex flex-col min-w-0">
            <span className="text-sm font-extrabold tracking-tight text-slate-900 uppercase leading-tight truncate">
              SAI ANALYSIS
            </span>
            <span className="text-[10px] font-mono font-semibold text-blue-600 truncate">
              {activeLabel}
            </span>
          </div>
        </div>
        <button
          type="button"
          onClick={() => setMobileOpen((prev) => !prev)}
          aria-expanded={mobileOpen}
          aria-controls="mobile-sidebar-drawer"
          aria-label={mobileOpen ? 'Close navigation menu' : 'Open navigation menu'}
          data-testid="mobile-nav-toggle"
          className="flex h-9 w-9 items-center justify-center rounded-xl bg-white/90 border border-slate-200/90 text-slate-800 shadow-sm hover:bg-white focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 shrink-0"
        >
          {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </div>

      {/* ── Mobile Slide-Over Navigation Drawer (< md) ── */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 md:hidden flex">
          <div
            className="fixed inset-0 bg-slate-900/40 backdrop-blur-[2px]"
            aria-hidden="true"
            onClick={() => setMobileOpen(false)}
          />
          <aside
            id="mobile-sidebar-drawer"
            role="dialog"
            aria-modal="true"
            aria-label="SAI ANALYSIS navigation"
            className="relative z-10 w-72 max-w-[85vw] h-full bg-[#eef2f7] border-r border-slate-200/90 shadow-2xl flex flex-col justify-between select-none"
          >
            <div className="flex items-center justify-between gap-2 px-4 py-3.5 border-b border-slate-200/80 shrink-0">
              <div className="flex items-center gap-2.5 min-w-0">
                <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-blue-600 text-white font-bold shrink-0">
                  <TrendingUp className="h-4 w-4" />
                </div>
                <span className="text-sm font-extrabold tracking-tight text-slate-900 uppercase truncate">
                  SAI ANALYSIS
                </span>
              </div>
              <button
                type="button"
                onClick={() => setMobileOpen(false)}
                aria-label="Close navigation menu"
                className="flex h-8 w-8 items-center justify-center rounded-lg text-slate-700 hover:bg-white/80 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 shrink-0"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            {renderNavContent()}
          </aside>
        </div>
      )}

      {/* ── Desktop Sticky Sidebar (md and up) ── */}
      <aside className="hidden md:flex w-64 lg:w-72 bg-[#eef2f7] border-r border-slate-200/80 shadow-[6px_0_18px_rgba(180,192,210,0.35)] flex-col justify-between shrink-0 sticky top-0 h-screen z-30 select-none">
        {/* ── Brand Logo Header ── */}
        <div className="flex items-center gap-3 px-5 py-4 border-b border-slate-200/80 shrink-0">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-600 text-white font-bold shadow-[3px_3px_10px_rgba(37,99,235,0.3)] shrink-0">
            <TrendingUp className="h-5 w-5" />
          </div>
          <div className="flex flex-col min-w-0">
            <span className="text-base font-extrabold tracking-tight text-slate-900 font-sans uppercase">
              SAI ANALYSIS
            </span>
            <span className="text-[9px] font-mono font-semibold text-blue-600 uppercase tracking-wider truncate">
              Financial Terminal • AI
            </span>
          </div>
        </div>
        {renderNavContent()}
      </aside>
    </>
  );
}
