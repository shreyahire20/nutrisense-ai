/** Non-interactive primitives: badges, notices, cards, lists, empty and loading states, text
 * (specs/NUTRI-18.md AC-2, AC-5; NFR-05, NFR-10). */
import { useId, type ElementType, type ReactNode } from "react";
import { Icon, type IconName } from "./Icon";

export type ConfidenceBand = "high" | "medium" | "low";

const BAND_LABEL = { high: "High", medium: "Medium", low: "Low" } as const;
const BAND_ICON: Record<ConfidenceBand, IconName> = {
  high: "filled-circle",
  medium: "half-circle",
  low: "circle",
};

/** NFR-05: every AI-derived value shows its confidence. The band is spelled out and drawn as a
 * filled / half / empty circle, so it reads without colour; user-added rows say so instead. */
export function ConfidenceBadge(
  props: { band: ConfidenceBand; confidence: number } | { band: "user"; confidence?: undefined },
) {
  if (props.band === "user") {
    return (
      <span className="badge" data-band="user">
        <Icon name="plus" size={12} />
        Added by you
      </span>
    );
  }
  return (
    <span className="badge" data-band={props.band}>
      <Icon name={BAND_ICON[props.band]} size={12} />
      {BAND_LABEL[props.band]} · {Math.round(props.confidence * 100)}%
    </span>
  );
}

const TONE_ICON = { info: "info", warning: "alert", error: "alert" } as const;

/** Status, warning and error messages (NFR-10). Errors and warnings are announced. */
export function Notice({
  tone,
  announce = tone !== "info",
  children,
}: {
  tone: "info" | "warning" | "error";
  /** Errors and warnings interrupt a screen reader by default; pass false for a standing hint. */
  announce?: boolean;
  children: ReactNode;
}) {
  return (
    <p className="notice" data-tone={tone} role={announce ? "alert" : undefined}>
      <Icon name={TONE_ICON[tone]} size={18} />
      <span>{children}</span>
    </p>
  );
}

type CardElement = "section" | "div" | "li" | "article";

export function Card({
  as = "div",
  muted = false,
  children,
  ...rest
}: {
  as?: CardElement;
  /** De-emphasised, e.g. a detected food the user has not included. */
  muted?: boolean;
  children: ReactNode;
  "aria-labelledby"?: string;
}) {
  const Element = as as ElementType;
  return (
    <Element className="card" data-muted={muted || undefined} {...rest}>
      {children}
    </Element>
  );
}

/** iOS inset grouped list: an optional header, rows on one rounded surface, an optional footer. */
export function ListGroup({
  header,
  footer,
  children,
}: {
  header?: ReactNode;
  footer?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="list-section">
      {header && <h2 className="list-header">{header}</h2>}
      <ul className="list-group">{children}</ul>
      {footer && <p className="list-footer">{footer}</p>}
    </section>
  );
}

interface ListRowProps {
  title: ReactNode;
  detail?: ReactNode;
  trailing?: ReactNode;
  icon?: IconName;
  onClick?: () => void;
}

/** One row of a ListGroup. With onClick it is a navigation button with a chevron. */
export function ListRow({ title, detail, trailing, icon, onClick }: ListRowProps) {
  const content = (
    <>
      {icon && (
        <span className="list-row-icon">
          <Icon name={icon} size={18} />
        </span>
      )}
      <span className="list-row-text">
        <span className="list-row-title">{title}</span>
        {detail && <span className="list-row-detail">{detail}</span>}
      </span>
      {trailing && <span className="list-row-trailing">{trailing}</span>}
    </>
  );
  return (
    <li className="list-row">
      {onClick ? (
        <button type="button" className="list-row-button" onClick={onClick}>
          {content}
          <span className="list-row-chevron">
            <Icon name="chevron-right" size={16} />
          </span>
        </button>
      ) : (
        <div className="list-row-content">{content}</div>
      )}
    </li>
  );
}

export function EmptyState({
  icon,
  title,
  message,
  action,
}: {
  icon: IconName;
  title: ReactNode;
  message?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="empty-state">
      <span className="empty-state-icon">
        <Icon name={icon} size={28} />
      </span>
      <p className="empty-state-title">{title}</p>
      {message && <p className="empty-state-message">{message}</p>}
      {action}
    </div>
  );
}

/** A spinner and a sentence saying what is happening – status feedback, never a bare spinner. */
export function Loading({ children }: { children: ReactNode }) {
  return (
    <p className="loading" aria-live="polite">
      <span className="spinner" aria-hidden="true" />
      <span>{children}</span>
    </p>
  );
}

type TextVariant = "body" | "secondary" | "footnote" | "headline" | "caption";

/** Running text in one of the type styles; the only way a screen sets text colour or size. */
export function Text({
  variant = "body",
  as = "p",
  children,
}: {
  variant?: TextVariant;
  as?: "p" | "span";
  children: ReactNode;
}) {
  const Element = as;
  return (
    <Element className="text" data-variant={variant}>
      {children}
    </Element>
  );
}

export function Photo({ src, alt }: { src: string; alt: string }) {
  return <img className="photo" src={src} alt={alt} />;
}

/** The app's mark: a leaf in a rounded tile, on the signed-out and onboarding screens. */
export function AppIcon() {
  return (
    <span className="app-icon" aria-hidden="true">
      <Icon name="leaf" size={34} />
    </span>
  );
}

/** A titled group of free-form content (chips, cards) on the page background – the same
 * header and spacing as a ListGroup, without the list surface. */
export function Section({
  title,
  footer,
  children,
  ...rest
}: {
  title: ReactNode;
  footer?: ReactNode;
  children: ReactNode;
  "aria-label"?: string;
}) {
  const headingId = useId();
  return (
    <section className="list-section" aria-labelledby={headingId} {...rest}>
      <h2 id={headingId} className="list-header">
        {title}
      </h2>
      {children}
      {footer && <p className="list-footer">{footer}</p>}
    </section>
  );
}

/** The uploaded diet-plan PDF, shown beside the extracted rules so they can be compared. */
export function PdfPreview({ src, title }: { src: string; title: string }) {
  return <iframe className="pdf-preview" title={title} src={src} />;
}
