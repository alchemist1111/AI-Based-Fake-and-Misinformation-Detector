import { useEffect, useRef } from "react";
import { useDispatch, useSelector } from "react-redux";
import { useNavigate } from "react-router-dom";
import { readNumber, writeNumber } from "../../lib/tabStorage";
import { selectAuthStatus, sessionEnded } from "./authSlice";

export const SIGNED_OUT_KEY = "fnd:signed-out";

/**
 * When the person signs out in one tab, every other open tab signs out too, instead of showing
 * a page whose session no longer exists.
 */
export function useSignOutSync() {
  const dispatch = useDispatch();
  const navigate = useNavigate();
  const status = useSelector(selectAuthStatus);
  const previous = useRef(status);
  const endedByOtherTab = useRef(false);

  // This tab ended its session: tell the others
  useEffect(() => {
    if (previous.current === "authenticated" && status === "anonymous") {
      if (endedByOtherTab.current) {
        endedByOtherTab.current = false;
        // This runs after the route guard has sent the person to sign in, so the note is kept
        navigate("/login", {
          replace: true,
          state: { notice: { variant: "warning", message: "You were signed out in another tab." } },
        });
      } else {
        writeNumber(SIGNED_OUT_KEY, Math.max(Date.now(), readNumber(SIGNED_OUT_KEY) + 1));
      }
    }
    previous.current = status;
  }, [status, navigate]);

  // Another tab ended its session: end ours too
  useEffect(() => {
    function onStorage(event) {
      if (event.key !== SIGNED_OUT_KEY || previous.current !== "authenticated") return;
      endedByOtherTab.current = true;
      dispatch(sessionEnded());
    }
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, [dispatch]);
}