import { useState } from "react";

/** Whether a sidebar section is folded, remembered across visits. */
export function useCollapsed(key: string): [boolean, () => void] {
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem(key) === "collapsed");
  function toggle() {
    localStorage.setItem(key, collapsed ? "open" : "collapsed");
    setCollapsed(!collapsed);
  }
  return [collapsed, toggle];
}

/** A section heading that folds the section, with how many items it holds. */
export function SectionHeading({ title, count, collapsed, onToggle }: {
  title: string;
  count: number | null;
  collapsed: boolean;
  onToggle: () => void;
}) {
  return (
    <h2>
      <button type="button" className="heading" aria-expanded={!collapsed} onClick={onToggle}>
        {title}
        {count !== null && count > 0 && <span className="count">{count}</span>}
        <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 6l4 4 4-4" /></svg>
      </button>
    </h2>
  );
}
