/** Form primitives: labelled Field, bare Input and Select for dense rows, and the photo/PDF
 * UploadTarget (specs/NUTRI-18.md AC-2). */
import type { InputHTMLAttributes, ReactNode, SelectHTMLAttributes } from "react";
import { Icon, type IconName } from "./Icon";

interface FieldProps extends InputHTMLAttributes<HTMLInputElement> {
  label: ReactNode;
}

/** A visible label above its input; the label element names the input. */
export function Field({ label, ...input }: FieldProps) {
  return (
    <label className="field">
      <span className="field-label">{label}</span>
      <input className="field-input" {...input} />
    </label>
  );
}

/** An input without its own visible label, for rows that name it with aria-label. */
export function Input(props: InputHTMLAttributes<HTMLInputElement>) {
  return <input className="field-input" {...props} />;
}

export function Select(props: SelectHTMLAttributes<HTMLSelectElement>) {
  return <select className="field-input" {...props} />;
}

/** iOS-style round check that is still a native checkbox underneath, so it keeps the checkbox
 * role, keyboard behaviour and label. Checked is a filled check, unchecked an empty circle:
 * the shape carries the state (AC-4). */
export function Checkbox({
  checked,
  onChange,
  children,
}: {
  checked: boolean;
  onChange: () => void;
  children: ReactNode;
}) {
  return (
    <label className="check">
      <input className="check-input" type="checkbox" checked={checked} onChange={onChange} />
      <span className="check-mark">
        <Icon name={checked ? "check-circle" : "circle"} size={26} />
      </span>
      <span className="check-label">{children}</span>
    </label>
  );
}

/** The big dashed drop zone that opens the file picker. It is the <label> of a visually hidden
 * file input, so tapping it opens the picker and its text names the input. */
export function UploadTarget({
  htmlFor,
  icon,
  title,
  hint,
}: {
  htmlFor: string;
  icon: IconName;
  title: ReactNode;
  hint?: ReactNode;
}) {
  return (
    <label htmlFor={htmlFor} className="upload-target">
      <span className="upload-target-icon">
        <Icon name={icon} size={32} />
      </span>
      <span className="upload-target-title">{title}</span>
      {hint && <span className="upload-target-hint">{hint}</span>}
    </label>
  );
}
