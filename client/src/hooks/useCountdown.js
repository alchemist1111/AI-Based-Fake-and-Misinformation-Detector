import { useCallback, useEffect, useState } from "react";

/** Counts down in whole seconds. `start(30)` begins a 30 second countdown; `remaining` is 0 when done. */
export function useCountdown() {
  const [endsAt, setEndsAt] = useState(null);
  const [remaining, setRemaining] = useState(0);

  useEffect(() => {
    if (endsAt === null) return undefined;
    const tick = () => {
      const left = Math.max(0, Math.ceil((endsAt - Date.now()) / 1000));
      setRemaining(left);
      if (left === 0) setEndsAt(null);
    };
    tick();
    const timer = setInterval(tick, 1000);
    return () => clearInterval(timer);
  }, [endsAt]);

  const start = useCallback((seconds) => {
    setRemaining(Math.ceil(seconds)); // at once, so the button is never briefly enabled
    setEndsAt(Date.now() + seconds * 1000);
  }, []);
  return { remaining, start };
}