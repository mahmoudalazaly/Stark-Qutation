import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";

/** The M365 callback on the backend redirects here with #token=XXX. */
export default function SSOLanding() {
  const { loginWithToken } = useAuth();
  const nav = useNavigate();

  useEffect(() => {
    const hash = window.location.hash || "";
    const m = hash.match(/token=([^&]+)/);
    if (m) {
      loginWithToken(decodeURIComponent(m[1])).then(() => nav("/")).catch(() => nav("/login"));
    } else {
      nav("/login");
    }
  }, []);

  return <div className="p-8 text-slate-500">Completing M365 sign-in…</div>;
}
