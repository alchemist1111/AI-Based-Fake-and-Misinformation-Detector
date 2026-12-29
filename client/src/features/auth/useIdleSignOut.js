import { useEffect, useRef } from "react";
import { useSignOut } from "./useSignOut";

const ACTIVITY_EVENTS = ["pointerdown", "pointermove", "keydown", "scroll", "touchstart", "wheel"];
const CHECK_EVERY_MS = 10_000;

/**
 * Signs the person out after `minutes` without any activity on this page. The check compares
 * clock times, so a laptop that slept past the limit signs out as soon as it wakes up.
 */
export function useIdleSignOut(minutes) {
  const signOut = useSignOut();
  const lastActivity = useRef(0);
  const done = useRef(false);

  useEffect(() => {
    lastActivity.current = Date.now();
    done.current = false;
    const limit = minutes * 60_000;

    const touch = () => {
      lastActivity.current = Date.now();
    };
    const check = () => {
      if (!done.current && Date.now() - lastActivity.current >= limit) {
        done.current = true;
        signOut("idle");
      }
    };

    ACTIVITY_EVENTS.forEach((name) => window.addEventListener(name, touch, { capture: true, passive: true }));
    document.addEventListener("visibilitychange", check);
    const timer = setInterval(check, CHECK_EVERY_MS);
    return () => {
      ACTIVITY_EVENTS.forEach((name) => window.removeEventListener(name, touch, { capture: true }));
      document.removeEventListener("visibilitychange", check);
      clearInterval(timer);
    };
  }, [minutes, signOut]);
}