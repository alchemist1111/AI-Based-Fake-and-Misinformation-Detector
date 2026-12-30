// Small, safe wrappers around localStorage. It can be missing or blocked (private mode, strict
// settings), and then the tabs simply do not share anything: nothing else breaks.
export function readNumber(key) {
  try {
    return Number(window.localStorage.getItem(key)) || 0;
  } catch {
    return 0;
  }
}

export function writeNumber(key, value) {
  try {
    window.localStorage.setItem(key, String(value));
  } catch {
    // not available: the tabs do not share this
  }
}