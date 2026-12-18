import { createContext, useContext, useEffect, useState } from "react";
import { api } from "../lib/api";
import { Button } from "./ui/button";
import { roleLabels } from "../lib/procurement";

export type User = { id: string; username: string; role: "ADMIN" | "PROCUREMENT" | "REVIEWER" | "AUDITOR" };
const AuthContext = createContext<User | null>(null);
export function useUser() { return useContext(AuthContext)!; }

export function Auth({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [checking, setChecking] = useState(true);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    api<{ user: User; csrf_token: string }>("/auth/me").then(data => { sessionStorage.setItem("csrf_token", data.csrf_token); setUser(data.user); }).catch(() => {}).finally(() => setChecking(false));
    const expired = () => { setUser(null); sessionStorage.removeItem("csrf_token"); };
    window.addEventListener("session-expired", expired);
    return () => window.removeEventListener("session-expired", expired);
  }, []);
  async function login(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(""); setBusy(true);
    const form = event.currentTarget;
    try {
      const data = await api<{ user: User; csrf_token: string }>("/auth/login", Object.fromEntries(new FormData(form)));
      sessionStorage.setItem("csrf_token", data.csrf_token); setUser(data.user); form.reset();
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  if (checking) return <p className="p-8 text-sm text-slate-600" role="status">Comprobando sesión…</p>;
  if (!user) return <main className="mx-auto mt-16 max-w-md p-5"><section className="panel space-y-5"><h1 className="text-2xl font-semibold">Iniciar sesión · ProcureAI</h1><p>Acceso de una sola organización. Solicite una cuenta al administrador.</p>{error && <p role="alert" className="error">{error}</p>}<form onSubmit={login} className="space-y-4"><label>Usuario<input name="username" autoComplete="username" required maxLength={80} /></label><label>Contraseña<input name="password" type="password" autoComplete="current-password" required maxLength={256} /></label><Button disabled={busy} type="submit">{busy ? "Ingresando…" : "Iniciar sesión"}</Button></form><p className="text-xs">Instalación nueva: crear el ADMIN mediante el procedimiento local documentado en README.</p></section></main>;
  return <AuthContext.Provider value={user}><div className="flex flex-wrap items-center justify-end gap-3 bg-slate-100 p-2 text-sm"><span className="min-w-0 break-all">{user.username} · {roleLabels[user.role]}</span><Button variant="outline" onClick={async () => { try { await api("/auth/logout", {}); sessionStorage.removeItem("csrf_token"); setUser(null); } catch (e) { setError((e as Error).message); } }}>Cerrar sesión</Button>{error && <p role="alert">{error}</p>}</div>{children}</AuthContext.Provider>;
}
