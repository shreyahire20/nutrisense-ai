/** Tappable primitives: Button, Chip, SegmentedControl, ToggleRow (specs/NUTRI-18.md AC-2, AC-4).
 *
 * Each renders exactly one element type, and its styles in design/components.css are qualified
 * by that element, so a style can no longer be borrowed by an element it was not built for. */
import type { ButtonHTMLAttributes, CSSProperties, ReactNode } from "react";
import { Icon, type IconName } from "./Icon";

export type ButtonVariant = "filled" | "tinted" | "gray" | "plain" | "destructive";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: "regular" | "large";
  /** Stretch to the width of the container (bottom action bars, stacked actions). */
  block?: boolean;
  icon?: IconName;
}

export function Button({
  variant = "filled",
  size = "regular",
  block = false,
  icon,
  type = "button",
  className,
  children,
  ...rest
}: ButtonProps) {
  const classes = ["btn", `btn-${variant}`, size === "large" && "btn-large", block && "btn-block", className]
    .filter(Boolean)
    .join(" ");
  return (
    <button type={type} className={classes} {...rest}>
      {icon && <Icon name={icon} />}
      <span>{children}</span>
    </button>
  );
}

/** An icon-only button. The label is its accessible name (and tooltip); the glyph is decoration.
 * Always a full 44 px target however small the icon. */
export function IconButton({
  icon,
  label,
  tone = "accent",
  onClick,
}: {
  icon: IconName;
  label: string;
  tone?: "accent" | "destructive";
  onClick: () => void;
}) {
  return (
    <button type="button" className="icon-btn" data-tone={tone} aria-label={label} title={label} onClick={onClick}>
      <Icon name={icon} size={22} />
    </button>
  );
}

interface ChipProps extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, "type"> {
  /** Omit for an action chip; pass a boolean for a toggle chip (then aria-pressed is set). */
  selected?: boolean;
  icon?: IconName;
}

/** A pill-shaped button. A toggle chip gains a check when selected, so the state never rests on
 * the fill colour alone (AC-4). */
export function Chip({ selected, icon, children, ...rest }: ChipProps) {
  const toggle = selected !== undefined;
  return (
    <button type="button" className="chip" aria-pressed={toggle ? selected : undefined} {...rest}>
      {selected ? <Icon name="check" size={16} /> : icon && <Icon name={icon} size={16} />}
      <span>{children}</span>
    </button>
  );
}

interface SegmentOption<T extends string> {
  value: T;
  label: string;
}

interface SegmentedControlProps<T extends string> {
  label: string;
  options: SegmentOption<T>[];
  value: T;
  onChange: (value: NoInfer<T>) => void;
  /** "buttons" (default) for a view switch; "radio" when the choice is a form value. */
  mode?: "buttons" | "radio";
  /** Radio group name; required in radio mode so each group is independent. */
  name?: string;
}

/** iOS segmented control. The selected segment sits under a raised thumb that slides with the
 * spring token; because it is a CSS transition it re-targets from wherever it is, so a quick
 * second tap reverses it mid-flight instead of waiting (apple-design §3). */
export function SegmentedControl<T extends string>({
  label,
  options,
  value,
  onChange,
  mode = "buttons",
  name,
}: SegmentedControlProps<T>) {
  const index = options.findIndex((option) => option.value === value);
  const thumbStyle = { "--index": index, "--count": options.length } as CSSProperties;
  return (
    <div
      className="segmented"
      role={mode === "radio" ? "radiogroup" : "group"}
      aria-label={label}
      style={{ "--count": options.length } as CSSProperties}
    >
      {index >= 0 && <span className="segmented-thumb" data-thumb aria-hidden="true" style={thumbStyle} />}
      {options.map((option) => {
        const selected = option.value === value;
        if (mode === "radio") {
          return (
            <label key={option.value} className="segment" data-selected={selected || undefined}>
              <input
                className="segment-input"
                type="radio"
                name={name}
                value={option.value}
                checked={selected}
                onChange={() => onChange(option.value)}
              />
              <span>{option.label}</span>
            </label>
          );
        }
        return (
          <button
            key={option.value}
            type="button"
            className="segment"
            aria-pressed={selected}
            onClick={() => onChange(option.value)}
          >
            {option.label}
          </button>
        );
      })}
    </div>
  );
}

interface ToggleRowProps {
  pressed: boolean;
  title: ReactNode;
  detail?: ReactNode;
  disabled?: boolean;
  onToggle: () => void;
}

/** A whole-row toggle (checklist slots). Done shows a filled check, not done an empty circle:
 * the shape carries the state, colour only reinforces it (AC-4). */
export function ToggleRow({ pressed, title, detail, disabled, onToggle }: ToggleRowProps) {
  return (
    <button type="button" className="toggle-row" aria-pressed={pressed} disabled={disabled} onClick={onToggle}>
      <span className="toggle-row-mark">
        <Icon name={pressed ? "check-circle" : "circle"} size={26} />
      </span>
      <span className="toggle-row-text">
        <span className="toggle-row-title">{title}</span>
        {detail && <span className="toggle-row-detail">{detail}</span>}
      </span>
    </button>
  );
}
