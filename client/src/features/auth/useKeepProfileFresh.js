import { useEffect } from "react";
import { useDispatch } from "react-redux";
import { authApi } from "./authApi";

/**
 * Reads the person's account again when they come back to the tab, so a change made elsewhere
 * (a role change, a suspension, a verified email) shows up without a manual reload.
 * A suspended person gets a 401 or 403 here, which the shared request code turns into a sign-out.
 */
export function useKeepProfileFresh() {
  const dispatch = useDispatch();
  useEffect(() => {
    const refresh = () => {
      if (document.visibilityState === "hidden") return;
      dispatch(authApi.endpoints.getMe.initiate(undefined, { forceRefetch: true })).unsubscribe();
    };
    document.addEventListener("visibilitychange", refresh);
    window.addEventListener("focus", refresh);
    return () => {
      document.removeEventListener("visibilitychange", refresh);
      window.removeEventListener("focus", refresh);
    };
  }, [dispatch]);
}