/** The frame every screen is built in (specs/NUTRI-18.md; apple-design §7, §12, §16).
 *
 * - A translucent nav bar with the way out on the left ("Where am I, how do I get out?"). Content
 *   scrolls underneath it; once the large title scrolls away, a compact title fades into the
 *   bar and the bar's edge appears – the iOS large-title behaviour.
 * - One large title, the screen's only h1.
 * - An optional bottom action bar in thumb reach, translucent, sticky.
 * - Entrance motion by navigation direction: a pushed screen arrives from the right, a popped
 *   one from the left, so every screen leaves the way it came. */
import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { Icon } from "./Icon";

export type NavDirection = "push" | "pop" | "none";

const Direction = createContext<NavDirection>("none");
export const NavDirectionProvider = Direction.Provider;

interface ScreenProps {
  title: ReactNode;
  back?: { label: string; onClick: () => void };
  trailing?: ReactNode;
  /** A short line under the large title. */
  subtitle?: ReactNode;
  actions?: ReactNode;
  /** Wider content column, for side-by-side review. */
  wide?: boolean;
  /** Centred, nav-bar-less layout for the signed-out screen. */
  hero?: boolean;
  children: ReactNode;
}

export function Screen({ title, back, trailing, subtitle, actions, wide, hero, children }: ScreenProps) {
  const direction = useContext(Direction);
  const titleRef = useRef<HTMLHeadingElement>(null);
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const heading = titleRef.current;
    if (!heading || typeof IntersectionObserver === "undefined") return;
    const observer = new IntersectionObserver(([entry]) => setScrolled(!entry.isIntersecting), {
      rootMargin: "-56px 0px 0px 0px",
    });
    observer.observe(heading);
    return () => observer.disconnect();
  }, []);

  return (
    <div
      className="app-screen"
      data-enter={direction}
      data-layout={hero ? "hero" : wide ? "wide" : undefined}
    >
      {!hero && (
        <header className="navbar" data-scrolled={scrolled || undefined}>
          <div className="navbar-inner">
            <div className="navbar-leading">
              {back && (
                <button type="button" className="nav-back" onClick={back.onClick}>
                  <Icon name="chevron-left" size={22} />
                  <span>{back.label}</span>
                </button>
              )}
            </div>
            <span className="navbar-title" data-compact-title aria-hidden="true">
              {title}
            </span>
            <div className="navbar-trailing">{trailing}</div>
          </div>
        </header>
      )}
      <main className="screen-content">
        <h1 ref={titleRef} className="large-title">
          {title}
        </h1>
        {subtitle && <p className="screen-subtitle">{subtitle}</p>}
        {children}
      </main>
      {actions && (
        <footer className="action-bar">
          <div className="action-bar-inner">{actions}</div>
        </footer>
      )}
    </div>
  );
}
