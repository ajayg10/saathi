"use client";

import * as React from "react";
import Link from "next/link";
import s from "./landing.module.css";

type Item = { label: string; href: string; route?: boolean; primary?: boolean };

export default function MobileMenu({ items }: { items: Item[] }) {
  const [open, setOpen] = React.useState(false);
  const panelId = React.useId();

  React.useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open]);

  const close = () => setOpen(false);

  return (
    <>
      <button
        type="button"
        className={s.menuBtn}
        aria-expanded={open}
        aria-controls={panelId}
        aria-label={open ? "Close menu" : "Open menu"}
        onClick={() => setOpen(!open)}
      >
        <span className={`${s.burger} ${open ? s.burgerOpen : ""}`} aria-hidden="true">
          <span />
          <span />
          <span />
        </span>
      </button>
      <nav id={panelId} className={s.menuPanel} hidden={!open} aria-label="Menu">
        {items.map((item) =>
          item.route ? (
            <Link key={item.label} href={item.href} className={item.primary ? s.menuPrimary : undefined} onClick={close}>
              {item.label}
            </Link>
          ) : (
            <a key={item.label} href={item.href} onClick={close}>
              {item.label}
            </a>
          )
        )}
      </nav>
    </>
  );
}
