"use client";

import * as React from "react";
import {
  CognitoIdentityProviderClient,
  ConfirmSignUpCommand,
  InitiateAuthCommand,
  SignUpCommand,
} from "@aws-sdk/client-cognito-identity-provider";
import {
  devLogin,
  devRegister,
  fetchAuthConfig,
  fetchMe,
  type AuthConfigResponse,
  type UserResponse,
  type UserRole,
} from "@/lib/http";

const TOKEN_STORAGE_KEY = "saathi_access_token";

interface AuthContextValue {
  user: UserResponse | null;
  token: string | null;
  authConfig: AuthConfigResponse | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (params: {
    email: string;
    password: string;
    name: string;
    role: UserRole;
  }) => Promise<{ requiresConfirmation: boolean }>;
  confirmRegistration: (email: string, code: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = React.createContext<AuthContextValue | undefined>(undefined);

function getCognitoSettings(config: AuthConfigResponse | null) {
  const region =
    config?.region || process.env.NEXT_PUBLIC_AWS_REGION || "ap-south-1";
  const clientId =
    config?.cognito_app_client_id || process.env.NEXT_PUBLIC_COGNITO_CLIENT_ID;
  if (!clientId) return null;
  return {
    client: new CognitoIdentityProviderClient({ region }),
    clientId,
  };
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = React.useState<UserResponse | null>(null);
  const [token, setToken] = React.useState<string | null>(null);
  const [authConfig, setAuthConfig] = React.useState<AuthConfigResponse | null>(
    null
  );
  const [loading, setLoading] = React.useState(true);

  React.useEffect(() => {
    let active = true;

    async function init() {
      try {
        const cfg = await fetchAuthConfig().catch(() => ({
          mode: (process.env.NEXT_PUBLIC_COGNITO_USER_POOL_ID
            ? "cognito"
            : "dev") as "cognito" | "dev",
          region: process.env.NEXT_PUBLIC_AWS_REGION || "ap-south-1",
          cognito_user_pool_id:
            process.env.NEXT_PUBLIC_COGNITO_USER_POOL_ID || null,
          cognito_app_client_id:
            process.env.NEXT_PUBLIC_COGNITO_CLIENT_ID || null,
        }));
        if (!active) return;
        setAuthConfig(cfg);

        const storedToken =
          typeof window !== "undefined"
            ? window.localStorage.getItem(TOKEN_STORAGE_KEY)
            : null;
        if (storedToken) {
          try {
            const me = await fetchMe(storedToken);
            if (!active) return;
            setToken(storedToken);
            setUser(me);
          } catch {
            window.localStorage.removeItem(TOKEN_STORAGE_KEY);
          }
        }
      } finally {
        if (active) setLoading(false);
      }
    }

    void init();
    return () => {
      active = false;
    };
  }, []);

  const login = React.useCallback(
    async (email: string, password: string) => {
      if (authConfig?.mode === "cognito") {
        const cognito = getCognitoSettings(authConfig);
        if (!cognito) {
          throw new Error("Cognito App Client is not configured.");
        }
        const resp = await cognito.client.send(
          new InitiateAuthCommand({
            AuthFlow: "USER_PASSWORD_AUTH",
            ClientId: cognito.clientId,
            AuthParameters: {
              USERNAME: email,
              PASSWORD: password,
            },
          })
        );
        const idToken = resp.AuthenticationResult?.IdToken;
        if (!idToken) {
          throw new Error("Cognito did not return an ID token.");
        }
        window.localStorage.setItem(TOKEN_STORAGE_KEY, idToken);
        const me = await fetchMe(idToken);
        setToken(idToken);
        setUser(me);
        return;
      }

      const res = await devLogin({ email, password });
      window.localStorage.setItem(TOKEN_STORAGE_KEY, res.access_token);
      setToken(res.access_token);
      setUser(res.user);
    },
    [authConfig]
  );

  const register = React.useCallback(
    async ({
      email,
      password,
      name,
      role,
    }: {
      email: string;
      password: string;
      name: string;
      role: UserRole;
    }) => {
      if (authConfig?.mode === "cognito") {
        const cognito = getCognitoSettings(authConfig);
        if (!cognito) {
          throw new Error("Cognito App Client is not configured.");
        }
        const resp = await cognito.client.send(
          new SignUpCommand({
            ClientId: cognito.clientId,
            Username: email,
            Password: password,
            UserAttributes: [
              { Name: "email", Value: email },
              { Name: "name", Value: name },
            ],
          })
        );
        return { requiresConfirmation: !resp.UserConfirmed };
      }

      const res = await devRegister({ email, password, name, role });
      window.localStorage.setItem(TOKEN_STORAGE_KEY, res.access_token);
      setToken(res.access_token);
      setUser(res.user);
      return { requiresConfirmation: false };
    },
    [authConfig]
  );

  const confirmRegistration = React.useCallback(
    async (email: string, code: string) => {
      const cognito = getCognitoSettings(authConfig);
      if (!cognito) {
        throw new Error("Cognito App Client is not configured.");
      }
      await cognito.client.send(
        new ConfirmSignUpCommand({
          ClientId: cognito.clientId,
          Username: email,
          ConfirmationCode: code,
        })
      );
    },
    [authConfig]
  );

  const logout = React.useCallback(() => {
    if (typeof window !== "undefined") {
      window.localStorage.removeItem(TOKEN_STORAGE_KEY);
    }
    setToken(null);
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        authConfig,
        loading,
        login,
        register,
        confirmRegistration,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = React.useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
