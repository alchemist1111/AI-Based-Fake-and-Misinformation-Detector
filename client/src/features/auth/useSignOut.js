import { useCallback } from "react";
import { useNavigate } from "react-router-dom";
import { useLogoutMutation } from "./authApi";

/**
 * Returns a function that signs the person out: the server ends the session and removes the
 * cookie, this device forgets the token, and the person lands on the sign-in page with a note.
 */
export function useSignOut() {
  const [logout] = useLogoutMutation();
  const navigate = useNavigate();

  return useCallback(async () => {
    const result = await logout();
    const notice = result.error
      ? {
          variant: "warning",
          message:
            "You are signed out on this device, but we could not reach the server to end the session there. It will end by itself after a short time without use.",
        }
      : { variant: "success", message: "You have been signed out." };
    navigate("/login", { replace: true, state: { notice } });
  }, [logout, navigate]);
}