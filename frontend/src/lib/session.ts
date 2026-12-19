// Session boundary: whatever the auth (httpOnly cookie or Clerk), the frontend's one
// duty here is wiping the react-query cache so one account's data never renders for the next.
import { queryClient } from "./queryClient";
import { apiPost, setAuthTokenGetter } from "./api";
import type { TokenGetter } from "./api";

export type SignOutHandler = (redirectTo: string) => Promise<unknown>;

let customSignOut: SignOutHandler | null = null;

// Token sign-in (Clerk) registers getToken + signOut once from a child inside the provider
// so every api* call sends a Bearer token and bare endSession() signs out via the provider.
export function configureAuthSession(
  config: { getToken: TokenGetter; signOut: SignOutHandler } | null,
): void {
  setAuthTokenGetter(config ? config.getToken : null);
  customSignOut = config ? config.signOut : null;
}

// Call after every successful login/signup, or whenever the active Clerk session changes.
export function beginSession(): void {
  queryClient.clear();
}

// Call from every sign-out control; clears cached account data before leaving the session.
export async function endSession(redirectTo: string = "/login"): Promise<void> {
  if (customSignOut) {
    // Clear before and after so the auth provider owns navigation without leaking cached data.
    queryClient.clear();
    try {
      await customSignOut(redirectTo);
    } finally {
      queryClient.clear();
    }
    return;
  }
  try {
    await apiPost("/auth/logout");
  } finally {
    queryClient.clear();
    window.location.assign(redirectTo);
  }
}
