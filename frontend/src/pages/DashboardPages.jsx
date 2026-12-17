import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ArrowRight,
  CheckCircle,
  Clock,
  FileText,
  LayoutDashboard,
  Users,
} from "lucide-react";
import { listDocuments, listUsers } from "../api/client";
import { useAuth } from "../context/AuthContext";
import AdminShell from "../components/AdminShell";
import WelcomeBanner from "../components/WelcomeBanner";
import { Spinner } from "../components/ui";
import { STATUS_LABELS, STATUS_STYLES } from "../constants";
import heroImage from "../assets/hero-campus.jpg";

const TONES = {
  indigo: {
    icon: "bg-indigo-50 text-indigo-700 ring-indigo-100",
    doodle: "text-indigo-400/55",
  },
  emerald: {
    icon: "bg-emerald-50 text-emerald-700 ring-emerald-100",
    doodle: "text-emerald-400/55",
  },
  amber: {
    icon: "bg-amber-50 text-amber-700 ring-amber-100",
    doodle: "text-amber-400/60",
  },
  slate: {
    icon: "bg-slate-100 text-slate-700 ring-slate-200",
    doodle: "text-slate-400/50",
  },
};

// Small hand-drawn sketches placed behind each stat.
const DOODLES = [
  (
    <>
      <path d="M12 58c8-20 26-36 46-38 16-2 30 6 30 20 0 12-14 22-28 20-11-2-15-14-5-22 13-10 34-10 50 0" />
      <path d="M92 10l6 6M102 8l-2 9M22 12l4 4" />
    </>
  ),
  (
    <>
      <path d="M14 24c18-10 34-10 52-2s30 8 44-2" />
      <path d="M12 40c20-8 36-8 54 0s28 8 44 0" />
      <path d="M18 56c16-6 30-6 46 0" />
      <circle cx="100" cy="18" r="2.2" fill="currentColor" stroke="none" />
    </>
  ),
  (
    <>
      <path d="M18 60C10 36 34 10 62 12c20 2 34 14 32 30-2 14-20 24-36 18-10-4-12-18-2-26 12-9 34-9 46 2" />
      <circle cx="102" cy="20" r="2.2" fill="currentColor" stroke="none" />
      <path d="M20 14l3 5M30 10l1 6" />
    </>
  ),
  (
    <>
      <path d="M20 62c6-26 24-46 50-50 18-2 34 6 36 20 2 12-10 24-26 26-12 2-24-4-26-16-2-10 8-18 20-18 14 0 26 8 34 20" />
      <path d="M98 12l7 4M104 24l6-3M16 18l4 4" />
    </>
  ),
];

function StatCard({ icon: Icon, label, value, tone = "indigo", variant = 0 }) {
  const palette = TONES[tone] ?? TONES.indigo;
  return (
    <div className="relative px-3 py-3.5">
      <svg
        viewBox="0 0 120 80"
        preserveAspectRatio="xMaxYMid meet"
        aria-hidden="true"
        className={`pointer-events-none absolute inset-y-0 right-0 z-0 my-auto h-16 w-28 ${palette.doodle}`}
      >
        <g
          fill="none"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          {DOODLES[variant % DOODLES.length]}
        </g>
      </svg>

      <div className="relative z-10 flex items-start justify-between gap-3">
        <div>
          <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-500">
            {label}
          </p>
          <p className="mt-1 text-2xl font-bold tracking-tight text-slate-900">
            {value}
          </p>
        </div>
        <span
          className={`flex h-8 w-8 items-center justify-center rounded-lg ring-1 ${palette.icon}`}
        >
          <Icon className="h-4 w-4" />
        </span>
      </div>
    </div>
  );
}

export default function DashboardPage({ onNavigate }) {
  const { token, user, logout } = useAuth();
  const navigate = useNavigate();

  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [users, setUsers] = useState([]);
  const [documents, setDocuments] = useState([]);

  function handleUnauthorized(err) {
    if (err?.status !== 401) return false;
    logout();
    navigate("/login", { replace: true });
    return true;
  }

  useEffect(() => {
    let alive = true;
    setLoading(true);
    Promise.all([listUsers(token), listDocuments(token)])
      .then(([userRows, documentRows]) => {
        if (!alive) return;
        setUsers(userRows);
        setDocuments(documentRows);
        setError("");
      })
      .catch((err) => {
        if (!alive || handleUnauthorized(err)) return;
        setError(err.message || "Le chargement a échoué.");
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  const indexed = documents.filter(
    (document) => document.status === "indexed",
  ).length;
  const waiting = documents.filter(
    (document) =>
      document.status === "waiting" || document.status === "running",
  ).length;

  const needle = search.trim().toLowerCase();
  const visibleDocuments = (
    needle
      ? documents.filter((document) =>
          [document.name, document.author, document.encadrant, document.filiere]
            .filter(Boolean)
            .join(" ")
            .toLowerCase()
            .includes(needle),
        )
      : documents
  ).slice(0, 5);

  return (
    <AdminShell
      view="dashboard"
      onNavigate={onNavigate}
      title="Tableau de bord"
      subtitle="Vue d'ensemble de la plateforme documentaire"
      HeaderIcon={LayoutDashboard}
      plain
      error={error}
      onCloseError={() => setError("")}
      hero={
        <WelcomeBanner
          name={user?.name || "Mesned"}
          imageUrl={heroImage}
          subtitle="Vue d'ensemble de la plateforme documentaire : suivez les documents, les indexations et les utilisateurs."
          searchValue={search}
          onSearchChange={setSearch}
          searchPlaceholder="Rechercher un document, un auteur…"
        />
      }
      sidebarOpen={sidebarOpen}
      onOpenSidebar={() => setSidebarOpen(true)}
      onCloseSidebar={() => setSidebarOpen(false)}
    >
      {loading ? (
        <div className="flex items-center justify-center gap-2 rounded-xl bg-white px-4 py-14 text-[11px] text-slate-500 ring-1 ring-slate-200">
          <Spinner className="h-4 w-4 text-indigo-600" /> Chargement…
        </div>
      ) : (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-x-2 gap-y-1 lg:grid-cols-4">
            <StatCard
              icon={Users}
              label="Utilisateurs"
              value={users.length}
              variant={0}
            />
            <StatCard
              icon={FileText}
              label="Documents"
              value={documents.length}
              tone="slate"
              variant={1}
            />
            <StatCard
              icon={CheckCircle}
              label="Indexés"
              value={indexed}
              tone="emerald"
              variant={2}
            />
            <StatCard
              icon={Clock}
              label="En attente"
              value={waiting}
              tone="amber"
              variant={3}
            />
          </div>

          <div className="grid grid-cols-1 gap-3">
            <div className="rounded-xl bg-white p-4 ring-1 ring-slate-200">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-xs font-semibold text-slate-900">
                    Derniers documents
                  </h2>
                  <p className="mt-0.5 text-[10px] text-slate-500">
                    Les mémoires les plus récemment ajoutés.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => onNavigate("documents")}
                  className="flex items-center gap-1 text-[11px] font-medium text-indigo-600 hover:text-indigo-700"
                >
                  Tout voir <ArrowRight className="h-3 w-3" />
                </button>
              </div>

              {visibleDocuments.length === 0 ? (
                <p className="py-8 text-center text-[11px] text-slate-400">
                  {needle
                    ? "Aucun document ne correspond à cette recherche."
                    : "Aucun document pour le moment."}
                </p>
              ) : (
                <div className="mt-3 divide-y divide-slate-100">
                  {visibleDocuments.map((document) => (
                    <div
                      key={document.id}
                      className="flex items-center justify-between gap-3 py-2"
                    >
                      <div className="flex min-w-0 items-center gap-2">
                        <FileText className="h-3.5 w-3.5 shrink-0 text-red-500" />
                        <div className="min-w-0">
                          <p className="truncate text-[11px] font-medium text-slate-800">
                            {document.name}
                          </p>
                          <p className="text-[10px] text-slate-500">
                            {document.filiere} · {document.encadrant}
                          </p>
                        </div>
                      </div>
                      <span
                        className={`inline-flex shrink-0 rounded-full px-2 py-0.5 text-[10px] font-medium ${
                          STATUS_STYLES[document.status] ??
                          STATUS_STYLES.waiting
                        }`}
                      >
                        {STATUS_LABELS[document.status] ?? document.status}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </AdminShell>
  );
}
