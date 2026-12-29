import { useCallback } from "react";
import { useNavigate } from "react-router-dom";
import { useLogoutMutation } from "./authApi";

const IDLE_NOTICE = {
  variant: "warning",
  message: "You were signed out because you were inactive. Please sign in again.",
};

/**
 * Returns a function that signs the person out: the server ends the session and removes the
 * cookie, this device forgets the token, and the person lands on the sign-in page with a note.
 * Call it with "idle" when the person is signed out for inactivity.
 */
export function useSignOut() {
  const [logout] = useLogoutMutation();
  const navigate = useNavigate();

  return useCallback(
    async (reason) => {
      const result = await logout();
      let notice;
      if (reason === "idle") notice = IDLE_NOTICE;
      else if (result.error)
        notice = {
          variant: "warning",
          message:
            "You are signed out on this device, but we could not reach the server to end the session there. It will end by itself after a short time without use.",
        };
      else notice = { variant: "success", message: "You have been signed out." };
      navigate("/login", { replace: true, state: { notice } });
    },
    [logout, navigate],
  );
}