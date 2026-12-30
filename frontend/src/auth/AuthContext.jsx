import { createContext, useContext, useEffect, useMemo, useState } from "react";
import { UserManager } from "oidc-client-ts";
import { apiRequest, setApiToken, setSessionEndedHandler } from "../api/client";

const AuthContext = createContext(null);

const AUTH_MODE = (import.meta.env.VITE_AUTH_MODE || "mock").toLowerCase();
const STORAGE_KEY = "bloodbridge_session_token";

function createOidcManager() {
  const authority =
    import.meta.env.VITE_OIDC_AUTHORITY || `${window.location.origin}/realms/bloodbridge`;
  const clientId = import.meta.env.VITE_OIDC_CLIENT_ID || "bloodbridge-web";
  return new UserManager({
    authority,
    client_id: clientId,
    redirect_uri: window.location.origin,
    response_type: "code",
    scope: "openid profile email",
    post_logout_redirect_uri: window.location.origin,
  });
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const oidcManager = useMemo(() => (AUTH_MODE === "oidc" ? createOidcManager() : null), []);

  useEffect(() => {
    let active = true;

    async function bootstrap() {
      try {
        if (AUTH_MODE === "oidc" && oidcManager) {
          if (window.location.search.includes("code=")) {
            const oidcUser = await oidcManager.signinRedirectCallback();
            window.history.replaceState({}, document.title, window.location.pathname);
            setApiToken(oidcUser.access_token);
            const me = await apiRequest("/api/me");
            if (active) {
              setToken(oidcUser.access_token);
              setUser(me);
            }
          } else {
            const existing = await oidcManager.getUser();
            if (existing && !existing.expired) {
              setApiToken(existing.access_token);
              const me = await apiRequest("/api/me");
              if (active) {
                setToken(existing.access_token);
                setUser(me);
              }
            }
          }
        } else {
          const savedToken = sessionStorage.getItem(STORAGE_KEY);
          if (savedToken) {
            setApiToken(savedToken);
            const me = await apiRequest("/api/me");
            if (active) {
              setToken(savedToken);
              setUser(me);
            }
          }
        }
      } catch (err) {
        sessionStorage.removeItem(STORAGE_KEY);
        setApiToken(null);
        if (active && err.status !== 401) {
          setError(`Sign-in could not be completed: ${err.message}`);
        }
      } finally {
        if (active) setLoading(false);
      }
    }

    bootstrap();
    return () => {
      active = false;
    };
  }, [oidcManager]);

  // Keycloak access tokens last 5 minutes and are renewed in the background: use each new one.
  useEffect(() => {
    if (!oidcManager) return undefined;
    const onRenewed = (oidcUser) => {
      setApiToken(oidcUser.access_token);
      setToken(oidcUser.access_token);
    };
    oidcManager.events.addUserLoaded(onRenewed);
    return () => oidcManager.events.removeUserLoaded(onRenewed);
  }, [oidcManager]);

  useEffect(() => {
    setSessionEndedHandler(() => {
      sessionStorage.removeItem(STORAGE_KEY);
      setApiToken(null);
      setToken(null);
      setUser(null);
      setError("Your session has ended. Please sign in again.");
    });
    return () => setSessionEndedHandler(null);
  }, []);

  async function signInWithOidc() {
    setError("");
    if (oidcManager) {
      await oidcManager.signinRedirect();
    }
  }

  async function signInAsMockRole(role) {
    setError("");
    try {
      const data = await apiRequest("/api/auth/mock-token", {
        method: "POST",
        body: JSON.stringify({ role }),
      });
      sessionStorage.setItem(STORAGE_KEY, data.access_token);
      setApiToken(data.access_token);
      setToken(data.access_token);
      setUser(data.user);
    } catch (err) {
      setError(err.message);
    }
  }

  async function signOut() {
    sessionStorage.removeItem(STORAGE_KEY);
    setApiToken(null);
    setToken(null);
    setUser(null);
    if (AUTH_MODE === "oidc" && oidcManager) {
      await oidcManager.signoutRedirect();
    }
  }

  return (
    <AuthContext.Provider
      value={{
        authMode: AUTH_MODE,
        user,
        token,
        loading,
        error,
        signInWithOidc,
        signInAsMockRole,
        signOut,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
