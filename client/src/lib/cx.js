// Joins class names, skipping anything empty: cx("a", false && "b", "c") -> "a c"
export const cx = (...names) => names.filter(Boolean).join(" ");