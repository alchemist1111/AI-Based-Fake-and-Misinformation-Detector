import { useEffect, useRef } from "react";
import { readNumber, writeNumber } from "../../lib/tabStorage";
import { useSignOut } from "./useSignOut";

const ACTIVITY_EVENTS = ["pointerdown", "pointermove", "keydown", "scroll", "touchstart", "wheel"];
const CHECK_EVERY_MS = 10_000;
const SHARE_EVERY_MS = 5_000;
export const ACTIVITY_KEY = "fnd:last-activity";

/**
 * Signs the person out after `minutes` without any activity. Activity in any open tab counts,
 * so a tab left in the background cannot end the session of the tab being used. The check
 * compares clock times, so a laptop that slept past the limit signs out as soon as it wakes up.
 */
export function useIdleSignOut(minutes) {
  const signOut = useSignOut();
  const lastActivity = useRef(0);
  const lastShared = useRef(0);
  const done = useRef(false);

  useEffect(() => {
    lastActivity.current = Date.now();
    done.current = false;
    const limit = minutes * 60_000;
    writeNumber(ACTIVITY_KEY, lastActivity.current);

    const touch = () => {
      const now = Date.now();
      lastActivity.current = now;
      if (now - lastShared.current >= SHARE_EVERY_MS) {
        lastShared.current = now;
        writeNumber(ACTIVITY_KEY, now);
      }
    };
    const check = () => {
      if (done.current) return;
      const latest = Math.max(lastActivity.current, readNumber(ACTIVITY_KEY));
      if (Date.now() - latest >= limit) {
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